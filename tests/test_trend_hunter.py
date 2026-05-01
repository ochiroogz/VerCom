"""Unit tests for TrendHunter agent.

Зорилго: scraping амжилттай/амжилтгүй, шинэ entrant detection, big-move
detection зэрэг гол decision path-уудыг бүрэн хамрах.

Бүх тест нь FakeDB + FakeScraper дээр ажиллана (жинхэнэ DB, browser
хэрэггүй). pytest-д pyodbc import-аас зайлсхийхийн тулд агентыг
`sys.modules`-д stub inject хийсэн conftest-ийн дагуу дуудна.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

import pytest


# ---------------------------------------------------------------------------
# Module-level: stub src.db + src.tools.platforms.ably_scraper imports
# ---------------------------------------------------------------------------
def _install_stubs():
    """pyodbc + playwright суугаагүй орчинд тест ажиллуулахын тулд stub.

    `unittest.mock.MagicMock` нь ямар ч attribute access-ыг accept хийдэг тул
    db_manager module-level `pyodbc.InterfaceError` гэх мэт хүсэлтэд ямар ч
    алдаа буцаахгүй.
    """
    from unittest.mock import MagicMock

    for name in ("pyodbc",):
        if name not in sys.modules:
            sys.modules[name] = MagicMock(name=name)

    for pkg in ("playwright", "playwright.sync_api",
                "patchright", "patchright.sync_api"):
        if pkg not in sys.modules:
            sys.modules[pkg] = MagicMock(name=pkg)

    if "emails" not in sys.modules:
        sys.modules["emails"] = MagicMock(name="emails")


_install_stubs()


# ---------------------------------------------------------------------------
# Now safe to import the agent
# ---------------------------------------------------------------------------
from src.db.db_manager import RankingSnapshotInput  # noqa: E402
from src.agents import trend_hunter as th_module  # noqa: E402


# ---------------------------------------------------------------------------
# Local product builder (mirrors AblyProduct shape, no import)
# ---------------------------------------------------------------------------
class _Prod:
    __slots__ = ("url", "title", "price", "rank", "seller", "image_url")

    def __init__(self, url, title, price, rank=None, seller=None, image_url=None):
        self.url = url
        self.title = title
        self.price = price
        self.rank = rank
        self.seller = seller
        self.image_url = image_url


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------
def _build_hunter(fake_db, fake_scraper, *, categories=None, limit=50,
                  seasonal_mode=None, seasonal_filter=None):
    """Инстанциат TrendHunter — DB + scraper инжект."""
    hunter = th_module.TrendHunter(
        categories=categories or ["전체"],
        limit_per_category=limit,
        scraper=fake_scraper,
        notify_new_entrants=False,
        seasonal_mode=seasonal_mode or "off",
        seasonal_filter=seasonal_filter,
    )
    hunter.db = fake_db
    return hunter


# ---------------------------------------------------------------------------
# TC 1: Happy path — 2 products scrape + insert
# ---------------------------------------------------------------------------
def test_basic_scrape_inserts_snapshots(fake_db, fake_scraper_factory):
    products = [
        _Prod("https://a-bly.com/p/1", "무지 반팔티", 19800, rank=1),
        _Prod("https://a-bly.com/p/2", "와이드 팬츠", 39000, rank=2),
    ]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = _build_hunter(fake_db, scraper, categories=["전체"])
    result = hunter.run()

    assert result.total_products == 2
    assert result.total_new_entrants == 2  # Бүгд шинэ
    assert result.total_big_moves == 0     # Анхны scan — big move байхгүй
    assert len(fake_db.snapshots) == 2
    assert len(fake_db.products) == 2
    assert all(row["Status"] == "Spotted" for row in fake_db.products.values())


# ---------------------------------------------------------------------------
# TC 2: Big move detection
# ---------------------------------------------------------------------------
def test_big_move_detection(fake_db, fake_scraper_factory):
    url = "https://a-bly.com/p/mover"
    # Өмнөх snapshot: rank 50
    fake_db.upsert_product_by_url(source_url=url, source_platform="ably",
                                    ably_price=29000, status="Spotted")
    fake_db.insert_snapshots_batch([
        RankingSnapshotInput(platform="ably", position=50, product_url=url,
                             category="전체", product_name="이전 이름", price=29000)
    ])

    # Шинэ scan: rank 5 (delta 45 → BIG MOVE)
    products = [_Prod(url, "Мүв гэнэ", 29000, rank=5)]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = _build_hunter(fake_db, scraper)
    result = hunter.run()

    assert result.total_products == 1
    assert result.total_new_entrants == 0       # Аль хэдийн байсан
    assert result.total_big_moves == 1


# ---------------------------------------------------------------------------
# TC 3: Below threshold — no big move reported
# ---------------------------------------------------------------------------
def test_small_move_not_flagged(fake_db, fake_scraper_factory):
    url = "https://a-bly.com/p/slow"
    fake_db.upsert_product_by_url(source_url=url, source_platform="ably",
                                    ably_price=29000, status="Spotted")
    fake_db.insert_snapshots_batch([
        RankingSnapshotInput(platform="ably", position=10, product_url=url,
                             category="전체", product_name="Тогтворжсон", price=29000)
    ])

    # Зөвхөн 5 position өөрчлөлт (threshold = 10)
    products = [_Prod(url, "Тогтворжсон", 29000, rank=15)]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = _build_hunter(fake_db, scraper)
    result = hunter.run()

    assert result.total_big_moves == 0


# ---------------------------------------------------------------------------
# TC 4: Multi-category aggregation
# ---------------------------------------------------------------------------
def test_multi_category_aggregation(fake_db, fake_scraper_factory):
    scripted = {
        "원피스": [_Prod("https://a-bly.com/p/10", "원피스1", 49000, rank=1)],
        "상의":   [_Prod("https://a-bly.com/p/11", "상의1", 29000, rank=1),
                   _Prod("https://a-bly.com/p/12", "상의2", 32000, rank=2)],
    }
    scraper = fake_scraper_factory(scripted)
    scraper.start()

    hunter = _build_hunter(fake_db, scraper, categories=["원피스", "상의"])
    result = hunter.run()

    assert len(result.categories) == 2
    assert result.total_products == 3
    assert result.total_new_entrants == 3
    # Category breakdown
    by_cat = {c.category: c for c in result.categories}
    assert by_cat["원피스"].products_scraped == 1
    assert by_cat["상의"].products_scraped == 2


# ---------------------------------------------------------------------------
# TC 5: Category failure — continues to next, records error
# ---------------------------------------------------------------------------
def test_category_failure_continues(fake_db, fake_scraper_factory):
    scripted = {
        "원피스": [_Prod("https://a-bly.com/p/20", "원피스1", 49000, rank=1)],
        "상의":   [_Prod("https://a-bly.com/p/21", "상의1", 29000, rank=1)],
    }
    scraper = fake_scraper_factory(scripted, raise_on=["원피스"])
    scraper.start()

    hunter = _build_hunter(fake_db, scraper, categories=["원피스", "상의"])
    result = hunter.run()

    # 원피스 амжилтгүй → үргэлжилж 상의 scrape хийсэн
    assert result.total_products == 1
    assert result.total_new_entrants == 1

    # Error log бичигдсэн
    error_logs = [l for l in fake_db.logs if l["level"] == "ERROR"]
    assert len(error_logs) == 1
    assert "원피스" in error_logs[0]["message"]


# ---------------------------------------------------------------------------
# TC 6: Scraper-ээс огт бараа ирэхгүй
# ---------------------------------------------------------------------------
def test_empty_scrape(fake_db, fake_scraper_factory):
    scraper = fake_scraper_factory({"전체": []})
    scraper.start()

    hunter = _build_hunter(fake_db, scraper)
    result = hunter.run()

    assert result.total_products == 0
    assert result.total_new_entrants == 0
    assert len(fake_db.snapshots) == 0


# ---------------------------------------------------------------------------
# TC 7: 중복 product (2-р run-д зөвхөн snapshot-оор update)
# ---------------------------------------------------------------------------
def test_repeat_scan_no_new_entrants(fake_db, fake_scraper_factory):
    url = "https://a-bly.com/p/repeat"
    products = [_Prod(url, "Давтагдах", 25000, rank=3)]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    # 1-р run: шинэ entrant
    hunter1 = _build_hunter(fake_db, scraper)
    r1 = hunter1.run()
    assert r1.total_new_entrants == 1
    assert len(fake_db.snapshots) == 1

    # 2-р run: шинэ entrant биш, rank ижил → no big move
    scraper2 = fake_scraper_factory({"전체": products})
    scraper2.start()
    hunter2 = _build_hunter(fake_db, scraper2)
    r2 = hunter2.run()

    assert r2.total_new_entrants == 0
    assert r2.total_big_moves == 0
    assert len(fake_db.snapshots) == 2  # 2-р snapshot insert хийгдсэн


# ---------------------------------------------------------------------------
# TC 8: Scraper owned by agent (start/close lifecycle)
# ---------------------------------------------------------------------------
def test_scraper_lifecycle_owned(fake_db, monkeypatch, fake_scraper_factory):
    scraper = fake_scraper_factory({"전체": []})

    # Agent-д scraper дамжуулахгүй — өөрөө үүсгэнэ
    monkeypatch.setattr(th_module, "AblyScraper", lambda: scraper)

    hunter = th_module.TrendHunter(
        categories=["전체"],
        limit_per_category=10,
        notify_new_entrants=False,
    )
    hunter.db = fake_db
    hunter.run()

    assert scraper.started is True
    assert scraper.closed is True


# ---------------------------------------------------------------------------
# TC 9: Scraper provided externally — агент close хийхгүй
# ---------------------------------------------------------------------------
def test_scraper_not_owned_not_closed(fake_db, fake_scraper_factory):
    scraper = fake_scraper_factory({"전체": []})
    scraper.start()

    hunter = _build_hunter(fake_db, scraper)
    hunter.run()

    assert scraper.started is True
    assert scraper.closed is False  # External → агент close хийхгүй
