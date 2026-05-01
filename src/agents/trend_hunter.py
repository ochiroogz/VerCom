"""trend_hunter.py — TrendHunter Agent.

Цаг тутамд нэг л удаа дуудагдах "хатуу хийдэг" агент:

1. Ably Best 100-ыг (.env-д тодорхойлсон бүх category-аар) scrape хийнэ.
2. Snapshots-ыг `RankingSnapshots` хүснэгтэд batch insert хийнэ.
3. `Products` хүснэгтэд URL-ээр upsert хийнэ.
   * Шинэ entrant бол `Status='Spotted'` тэмдэглэж log болон email явуулна.
   * Position 24 цагт 10+ позиц өөрчлөгдсөн бараануудад "BIG MOVE" мэдэгдэнэ.
4. `SystemLogs`-д ажиллагааны товч лог үлдээнэ.

CLI:
    python -m src.agents.trend_hunter
    python -m src.agents.trend_hunter --categories 전체,원피스 --limit 50
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import RankingSnapshotInput, get_db
from src.tools.integrations import send_email
from src.tools.platforms.ably_scraper import AblyProduct, AblyScraper
from src.utils.logging import configure_logging

load_dotenv()

# ---------------------------------------------------------------------------
# Constants / Config
# ---------------------------------------------------------------------------
DEFAULT_CATEGORIES = ["전체"]
SOURCE_NAME = "TrendHunter"
PLATFORM = "ably"

BIG_MOVE_THRESHOLD = 10  # 24 цагт 10+ позиц өөрчлөгдвөл alert

# ---------------------------------------------------------------------------
# Result DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class CategoryResult:
    category: str
    products_scraped: int
    new_entrants: int
    big_moves: int


@dataclass(slots=True)
class TrendScanResult:
    started_at: datetime
    finished_at: datetime
    categories: list[CategoryResult] = field(default_factory=list)
    total_products: int = 0
    total_new_entrants: int = 0
    total_big_moves: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"TrendHunter scan finished in {self.duration_s:.1f}s",
            f"  - {len(self.categories)} categories",
            f"  - {self.total_products} products",
            f"  - {self.total_new_entrants} new entrants",
            f"  - {self.total_big_moves} big moves",
        ]
        if self.errors:
            lines.append(f"  - {len(self.errors)} errors:")
            for e in self.errors:
                lines.append(f"      * {e}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class TrendHunter:
    """Ably Best 100-аас trend detect хийх агент."""

    def __init__(
        self,
        *,
        categories: Optional[list[str]] = None,
        limit_per_category: int = 100,
        scraper: Optional[AblyScraper] = None,
        notify_new_entrants: bool = True,
    ) -> None:
        self.categories = categories or self._categories_from_env()
        self.limit = limit_per_category
        self._scraper = scraper
        self._owns_scraper = scraper is None
        self.notify = notify_new_entrants
        self.db = get_db()

    @staticmethod
    def _categories_from_env() -> list[str]:
        raw = os.getenv("ABLY_CATEGORIES", "")
        cats = [c.strip() for c in raw.split(",") if c.strip()]
        return cats or DEFAULT_CATEGORIES

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    def run(self) -> TrendScanResult:
        result = TrendScanResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )

        if self._scraper is None:
            self._scraper = AblyScraper()
            self._scraper.start()

        try:
            for category in self.categories:
                cat_result = self._scan_category(category)
                result.categories.append(cat_result)
                result.total_products += cat_result.products_scraped
                result.total_new_entrants += cat_result.new_entrants
                result.total_big_moves += cat_result.big_moves
        except Exception as exc:  # noqa: BLE001
            logger.exception("TrendHunter run-д алдаа гарлаа.")
            result.errors.append(str(exc))
        finally:
            if self._owns_scraper and self._scraper is not None:
                self._scraper.close()
            result.finished_at = datetime.now(timezone.utc)

        # Эцсийн товч лог
        summary = result.summary()
        logger.info(summary)
        self.db.log("INFO", summary, source=SOURCE_NAME)

        # Critical алдаа гарвал email
        if result.errors and self.notify:
            send_email(
                subject=f"[VerCom] TrendHunter ALERT — {len(result.errors)} error(s)",
                body=summary,
            )
        return result

    # ------------------------------------------------------------------ #
    # Per-category scan
    # ------------------------------------------------------------------ #
    def _scan_category(self, category: str) -> CategoryResult:
        logger.info("=== Category: {} ===", category)
        cat_label = None if category in ("전체", "all", "ALL") else category

        try:
            products = self._scraper.scrape_best(  # type: ignore[union-attr]
                limit=self.limit, category_label=cat_label
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("{} category scrape амжилтгүй: {}", category, exc)
            self.db.log(
                "ERROR",
                f"Category {category} scrape failed: {exc}",
                source=SOURCE_NAME,
            )
            return CategoryResult(category=category, products_scraped=0,
                                  new_entrants=0, big_moves=0)

        # 1) ЭХЛЭЭД previous snapshot-ууд capture хийнэ (batch insert-ээс өмнө!)
        #    Энэ нь big-move detection-д хуучин position-той харьцуулах боломжийг өгнө.
        previous_by_url: dict[str, Any] = {}
        for p in products:
            prev = self.db.latest_snapshot(p.url, platform=PLATFORM)
            if prev is not None:
                previous_by_url[p.url] = prev

        # 2) Snapshots batch insert
        snapshots = [
            RankingSnapshotInput(
                platform=PLATFORM,
                position=p.rank or 0,
                product_url=p.url,
                category=category,
                product_name=p.title,
                price=p.price,
                seller_name=p.seller,
                image_url=p.image_url,
            )
            for p in products
        ]
        self.db.insert_snapshots_batch(snapshots)

        # 3) Per-product upsert + new entrant / big move detection
        new_entrants = 0
        big_moves = 0
        for p in products:
            previous = previous_by_url.get(p.url)
            _pid, is_new = self.db.upsert_product_by_url(
                source_url=p.url,
                source_platform=PLATFORM,
                ably_price=p.price,
                status="Spotted",
                product_name=p.title or None,
            )
            if is_new:
                new_entrants += 1
                logger.success(
                    "🆕 NEW ENTRANT [{}] rank={} title={!r}",
                    category, p.rank, p.title,
                )
                self.db.log(
                    "INFO",
                    f"NEW ENTRANT cat={category} rank={p.rank} title={p.title!r}",
                    source=SOURCE_NAME,
                )
            elif previous and p.rank:
                # `previous` нь batch insert-ээс өмнө capture хийсэн — бодит
                # өмнөх snapshot. Тиймээс delta тооцох боломжтой.
                delta = previous.position - p.rank  # эерэг бол up
                if abs(delta) >= BIG_MOVE_THRESHOLD:
                    big_moves += 1
                    direction = "↑" if delta > 0 else "↓"
                    logger.info(
                        "{} BIG MOVE [{}] {}→{} ({:+d}) {!r}",
                        direction, category, previous.position, p.rank, delta,
                        p.title,
                    )

        if new_entrants and self.notify:
            send_email(
                subject=f"[VerCom] {new_entrants} new entrants in {category}",
                body=f"TrendHunter category={category} өдөр шинэ {new_entrants} bara олов.",
            )

        return CategoryResult(
            category=category,
            products_scraped=len(products),
            new_entrants=new_entrants,
            big_moves=big_moves,
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    configure_logging()

    parser = argparse.ArgumentParser(description="TrendHunter agent")
    parser.add_argument("--categories", type=str, default=None,
                        help="Comma-separated, default: ABLY_CATEGORIES from .env")
    parser.add_argument("--limit", type=int, default=int(os.getenv("HOURLY_SCAN_LIMIT", "100")))
    parser.add_argument("--no-email", action="store_true", help="Имэйл явуулахгүй")
    args = parser.parse_args()

    cats = [c.strip() for c in args.categories.split(",")] if args.categories else None
    agent = TrendHunter(
        categories=cats,
        limit_per_category=args.limit,
        notify_new_entrants=not args.no_email,
    )
    out = agent.run()
    print("\n" + out.summary())
