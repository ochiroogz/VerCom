"""Pytest fixtures — shared across all tests.

Gol зарчим: pytest-г **жинхэнэ DB / жинхэнэ browser-гүйгээр** ажиллуулах.
DB болон scraper-уудыг fixture-ээр mock хийнэ.
"""
from __future__ import annotations

import sys
from unittest.mock import MagicMock


# ---------------------------------------------------------------------------
# Global stubs — suулгагдаагүй heavy dependency-г MagicMock-оор солино.
# Энэ нь pytest-ийн бусад module-уудыг collect хийхэд шаардлагатай.
# ---------------------------------------------------------------------------
for _name in ("pyodbc",):
    if _name not in sys.modules:
        sys.modules[_name] = MagicMock(name=_name)

for _pkg in ("playwright", "playwright.sync_api",
             "patchright", "patchright.sync_api"):
    if _pkg not in sys.modules:
        sys.modules[_pkg] = MagicMock(name=_pkg)

if "emails" not in sys.modules:
    sys.modules["emails"] = MagicMock(name="emails")


from dataclasses import dataclass  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from typing import Any, Optional  # noqa: E402

import pytest  # noqa: E402


# ---------------------------------------------------------------------------
# Lightweight DTO replicas (тестэд зориулсан, src-ээс import хийхгүй)
# ---------------------------------------------------------------------------
@dataclass
class StubSnapshot:
    snapshot_id: int
    snapshot_at: datetime
    platform: str
    category: Optional[str]
    position: int
    product_url: str
    product_name: Optional[str] = None
    price: Optional[int] = None
    seller_name: Optional[str] = None
    image_url: Optional[str] = None


# ---------------------------------------------------------------------------
# Fake DB manager — In-memory substitute for real MSSQL
# ---------------------------------------------------------------------------
class FakeDB:
    """
    In-memory DB substitute. Exposes the subset of the real `DBManager`
    API that the agents touch. New methods should be added here on demand.
    """

    def __init__(self) -> None:
        self.products: dict[str, dict[str, Any]] = {}   # url -> product row
        self.snapshots: list[StubSnapshot] = []
        self.logs: list[dict[str, Any]] = []
        self._next_product_id = 1
        self._next_snapshot_id = 1

    # -------- Products -------- #
    def upsert_product_by_url(
        self,
        *,
        source_url: str,
        source_platform: str = "ably",
        ably_price: Optional[int] = None,
        status: str = "Spotted",
        product_name: Optional[str] = None,
    ) -> tuple[int, bool]:
        existing = self.products.get(source_url)
        if existing:
            existing["AblyPrice"] = ably_price or existing.get("AblyPrice")
            existing["ProductName"] = product_name or existing.get("ProductName")
            existing["Status"] = status if existing.get("Status") != "Ignored" else existing["Status"]
            return existing["ProductID"], False
        pid = self._next_product_id
        self._next_product_id += 1
        self.products[source_url] = {
            "ProductID": pid,
            "SourceURL": source_url,
            "SourcePlatform": source_platform,
            "AblyPrice": ably_price,
            "ProductName": product_name,
            "Status": status,
            "StatusReason": None,
            "ProductName": None,
            "Description": None,
        }
        return pid, True

    def update_product_status(
        self,
        product_id: int,
        status: str,
        *,
        reason: Optional[str] = None,
    ) -> None:
        for row in self.products.values():
            if row["ProductID"] == product_id:
                row["Status"] = status
                row["StatusReason"] = reason
                break

    def product_exists(self, source_url: str) -> bool:
        return source_url in self.products

    def query_dict(self, sql: str, params: tuple = ()) -> list[dict]:
        """Simple matcher: 'WHERE Status = \\'Spotted\\'' → filter products."""
        if "Status = 'Spotted'" in sql:
            return [dict(r) for r in self.products.values() if r["Status"] == "Spotted"]
        return []

    # -------- Snapshots -------- #
    def insert_snapshots_batch(self, inputs: list[Any]) -> int:
        inserted = 0
        for inp in inputs:
            snap = StubSnapshot(
                snapshot_id=self._next_snapshot_id,
                snapshot_at=datetime.now(timezone.utc),
                platform=inp.platform,
                category=inp.category,
                position=inp.position,
                product_url=inp.product_url,
                product_name=inp.product_name,
                price=inp.price,
                seller_name=inp.seller_name,
                image_url=inp.image_url,
            )
            self.snapshots.append(snap)
            self._next_snapshot_id += 1
            inserted += 1
        return inserted

    def latest_snapshot(self, product_url: str, platform: str = "ably"
                        ) -> Optional[StubSnapshot]:
        matches = [s for s in self.snapshots
                   if s.product_url == product_url and s.platform == platform]
        if not matches:
            return None
        return sorted(matches, key=lambda s: s.snapshot_at)[-1]

    # -------- Logs -------- #
    def log(self, level: str, message: str,
            source: Optional[str] = None, context: Any = None) -> None:
        self.logs.append({
            "level": level, "message": message, "source": source,
            "context": context, "at": datetime.now(timezone.utc),
        })


@pytest.fixture
def fake_db() -> FakeDB:
    return FakeDB()


# ---------------------------------------------------------------------------
# Fake AblyScraper
# ---------------------------------------------------------------------------
class FakeAblyProduct:
    """Mirror of `src.tools.platforms.ably_scraper.AblyProduct` for tests."""
    def __init__(self, url: str, title: str, price: int, *,
                 rank: Optional[int] = None, seller: Optional[str] = None,
                 image_url: Optional[str] = None) -> None:
        self.url = url
        self.title = title
        self.price = price
        self.rank = rank
        self.seller = seller
        self.image_url = image_url


class FakeScraper:
    """Records scrape calls and returns scripted products."""

    def __init__(self, scripted_products: Optional[dict[Optional[str], list]] = None,
                 raise_on: Optional[list[str]] = None) -> None:
        self.scripted = scripted_products or {}
        self.raise_on = set(raise_on or [])
        self.calls: list[tuple] = []
        self.started = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def close(self) -> None:
        self.closed = True

    def scrape_best(self, *, limit: int = 100,
                    category_label: Optional[str] = None) -> list:
        self.calls.append((limit, category_label))
        # Agent-аас "전체" → None map хийдэг тул raise_on матч-г хоёулах нь:
        trigger_aliases = {category_label}
        if category_label is None:
            trigger_aliases.add("전체")
        if trigger_aliases & self.raise_on:
            raise RuntimeError(f"Simulated scrape failure for {category_label}")
        # Хайгч key: хэрэв None → "전체"-г бас оролдоно
        if category_label in self.scripted:
            return self.scripted[category_label]
        if category_label is None and "전체" in self.scripted:
            return self.scripted["전체"]
        return []


@pytest.fixture
def fake_scraper_factory():
    """Return a factory to build FakeScraper with specific data."""

    def _factory(products: Optional[dict[Optional[str], list]] = None,
                 raise_on: Optional[list[str]] = None) -> FakeScraper:
        return FakeScraper(products, raise_on)

    return _factory


# ---------------------------------------------------------------------------
# Patch email + db singletons
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _silence_email(monkeypatch):
    """Yavuulах email-ийг бүгдийг үл тоомсорлоно (test isolation)."""
    import src.tools.integrations.email_sender as sender
    monkeypatch.setattr(sender, "send_email", lambda **kw: True)


@pytest.fixture(autouse=True)
def _disable_email_env(monkeypatch):
    """EMAIL_ENABLED=false-ийг баталгаажуулна."""
    monkeypatch.setenv("EMAIL_ENABLED", "false")
