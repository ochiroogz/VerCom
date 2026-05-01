"""TrendHunter × SeasonalFilter integration tests.

Fake keyword source-оор season-based filter-ийг TrendHunter-т inject хийж,
yстгах/тэмдэглэх үйл явцыг шалгана.
"""
from __future__ import annotations

import sys

# Match the module stubbing approach from test_trend_hunter.py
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


from src.agents import trend_hunter as th_module  # noqa: E402
from src.knowledge.seasonal import (  # noqa: E402
    Keyword,
    SeasonalFilter,
    SeasonalTag,
)


class _Prod:
    __slots__ = ("url", "title", "price", "rank", "seller", "image_url")

    def __init__(self, url, title, price, rank=None, seller=None, image_url=None):
        self.url = url
        self.title = title
        self.price = price
        self.rank = rank
        self.seller = seller
        self.image_url = image_url


class _FakeKeywordSource:
    """In-memory keyword source + persistence counter."""

    def __init__(self, keywords):
        self.keywords = keywords
        self.persisted: list[tuple[str, int | None, list[SeasonalTag]]] = []

    def list_keywords(self, season):
        return list(self.keywords)

    def persist_tags(self, product_url, product_id, tags):
        self.persisted.append((product_url, product_id, list(tags)))
        return len(tags)


def _summer_filter() -> tuple[SeasonalFilter, _FakeKeywordSource]:
    src = _FakeKeywordSource([
        Keyword(1, "반팔",  "반팔",  "Summer", "Include", 1, "Top"),
        Keyword(2, "린넨",  "린넨",  "Summer", "Include", 1, "Material"),
        Keyword(3, "원피스", "원피스", "Summer", "Include", 1, "Dress"),
        Keyword(10, "니트", "니트", "Summer", "Exclude", 2, "Top"),
        Keyword(11, "패딩", "패딩", "Summer", "Exclude", 1, "Outer"),
        Keyword(14, "겨울", "겨울", "Summer", "Exclude", 1, "Other"),
    ])
    sf = SeasonalFilter(season="Summer", source=src)
    return sf, src


# ---------------------------------------------------------------------------
# TC 1: tag_only mode — tag applied + persisted, but no products dropped
# ---------------------------------------------------------------------------
def test_tag_only_mode_counts_seasons(fake_db, fake_scraper_factory):
    sf, src = _summer_filter()

    products = [
        _Prod("https://a-bly.com/p/summer1", "린넨 반팔 원피스 2026",  39000, rank=1),
        _Prod("https://a-bly.com/p/winter1", "오버핏 울 롱 니트", 29000, rank=2),
        _Prod("https://a-bly.com/p/neutral", "베이직 티셔츠 화이트", 19000, rank=3),
    ]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = th_module.TrendHunter(
        categories=["전체"],
        limit_per_category=10,
        scraper=scraper,
        notify_new_entrants=False,
        seasonal_mode="tag_only",
        seasonal_filter=sf,
    )
    hunter.db = fake_db
    result = hunter.run()

    # All 3 products scraped, snapshotted, upserted (nothing dropped)
    assert result.total_products == 3
    assert result.total_new_entrants == 3
    assert len(fake_db.products) == 3
    assert len(fake_db.snapshots) == 3

    # Seasonal stats
    assert result.total_in_season == 1      # summer1
    assert result.total_out_of_season == 1  # winter1
    assert result.total_seasonal_skipped == 0
    assert result.season == "Summer"

    # Tags persisted for matched products (summer1, winter1 — not neutral)
    persisted_urls = [url for url, _, _ in src.persisted]
    assert "https://a-bly.com/p/summer1" in persisted_urls
    assert "https://a-bly.com/p/winter1" in persisted_urls
    assert "https://a-bly.com/p/neutral" not in persisted_urls


# ---------------------------------------------------------------------------
# TC 2: skip_out_of_season mode — winter products skipped from Products
# ---------------------------------------------------------------------------
def test_skip_out_of_season_drops_winter(fake_db, fake_scraper_factory):
    sf, _ = _summer_filter()

    products = [
        _Prod("https://a-bly.com/p/s1", "여름 린넨 반팔",  29000, rank=1),
        _Prod("https://a-bly.com/p/w1", "겨울 패딩 코트 롱", 89000, rank=2),
        _Prod("https://a-bly.com/p/w2", "오버핏 울 니트", 45000, rank=3),
        _Prod("https://a-bly.com/p/n1", "흰색 베이직 티셔츠", 15000, rank=4),
    ]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = th_module.TrendHunter(
        categories=["전체"],
        limit_per_category=10,
        scraper=scraper,
        notify_new_entrants=False,
        seasonal_mode="skip_out_of_season",
        seasonal_filter=sf,
    )
    hunter.db = fake_db
    result = hunter.run()

    # Snapshots include ALL products — historical data must stay complete
    assert len(fake_db.snapshots) == 4

    # But Products table excludes the 2 winter items
    assert len(fake_db.products) == 2
    upserted_urls = set(fake_db.products.keys())
    assert "https://a-bly.com/p/s1" in upserted_urls
    assert "https://a-bly.com/p/n1" in upserted_urls  # neutral kept
    assert "https://a-bly.com/p/w1" not in upserted_urls
    assert "https://a-bly.com/p/w2" not in upserted_urls

    # Metrics reflect the drop
    assert result.total_products == 4              # scraped count
    assert result.total_seasonal_skipped == 2
    assert result.total_new_entrants == 2          # only 2 upserted
    assert result.total_in_season == 1
    assert result.total_out_of_season == 2


# ---------------------------------------------------------------------------
# TC 3: off mode — seasonal disabled entirely
# ---------------------------------------------------------------------------
def test_seasonal_off_mode(fake_db, fake_scraper_factory):
    sf, src = _summer_filter()

    products = [
        _Prod("https://a-bly.com/p/x1", "겨울 패딩 두툼", 89000, rank=1),
    ]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = th_module.TrendHunter(
        categories=["전체"],
        limit_per_category=10,
        scraper=scraper,
        notify_new_entrants=False,
        seasonal_mode="off",
        seasonal_filter=sf,
    )
    hunter.db = fake_db
    result = hunter.run()

    assert len(fake_db.products) == 1           # not filtered out
    assert result.total_in_season == 0          # no evaluation performed
    assert result.total_out_of_season == 0
    assert result.total_seasonal_skipped == 0
    assert result.season is None                # not reported when off
    assert src.persisted == []                  # no persistence either


# ---------------------------------------------------------------------------
# TC 4: summary() mentions seasonal stats when active
# ---------------------------------------------------------------------------
def test_summary_reports_seasonal_when_active(fake_db, fake_scraper_factory):
    sf, _ = _summer_filter()

    products = [
        _Prod("https://a-bly.com/p/a", "린넨 반팔", 25000, rank=1),
        _Prod("https://a-bly.com/p/b", "겨울 패딩", 99000, rank=2),
    ]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = th_module.TrendHunter(
        categories=["전체"], limit_per_category=5, scraper=scraper,
        notify_new_entrants=False, seasonal_mode="skip_out_of_season",
        seasonal_filter=sf,
    )
    hunter.db = fake_db
    result = hunter.run()
    summary = result.summary()

    assert "season=Summer" in summary
    assert "in-season=1" in summary
    assert "out-of-season=1" in summary
    assert "skipped=1" in summary


# ---------------------------------------------------------------------------
# TC 5: Invalid seasonal_mode falls back to tag_only
# ---------------------------------------------------------------------------
def test_invalid_mode_defaults_to_tag_only(fake_db, fake_scraper_factory):
    sf, _ = _summer_filter()
    products = [_Prod("https://a-bly.com/p/z", "겨울 패딩", 89000, rank=1)]
    scraper = fake_scraper_factory({"전체": products})
    scraper.start()

    hunter = th_module.TrendHunter(
        categories=["전체"], limit_per_category=5, scraper=scraper,
        notify_new_entrants=False, seasonal_mode="bogus_unknown_mode",
        seasonal_filter=sf,
    )
    hunter.db = fake_db
    assert hunter.seasonal_mode == "tag_only"

    result = hunter.run()
    # tag_only preserves everything, just tags
    assert len(fake_db.products) == 1
    assert result.total_out_of_season == 1
    assert result.total_seasonal_skipped == 0
