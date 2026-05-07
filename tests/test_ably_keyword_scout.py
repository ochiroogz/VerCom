"""Unit tests for AblyKeywordScout agent.

Бүх тест нь жинхэнэ DB / browser-гүйгээр ажиллана:
- DB → in-memory `FakeKeywordDB`
- Scraper → `FakeKeywordScraper` (scripted scrape_search + fetch_detail)

Гол шалгалтууд:
- Window slice (rank_from..rank_to) зөв хийгдэж байна
- Stage 1 filter (sourcing rules) брэнд барааг REJECT хийдэг
- Even-sample нь detail_limit-ээс хэтэрсэн үед ажиллана
- Score-ийн дарааллаар top-N ялгана
- DB-д бичих row тоо нь expected
- --dry-run үед DB бичихгүй
- --no-detail үед fetch_detail дуудагдахгүй
"""
from __future__ import annotations

import sys
from unittest.mock import MagicMock


def _install_stubs():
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


from typing import Optional  # noqa: E402

import pytest  # noqa: E402

from src.agents import ably_keyword_scout as scout_module  # noqa: E402
from src.db.db_manager import (  # noqa: E402
    KeywordRow,
    KeywordSearchResultInput,
)
from src.tools.platforms.ably_scraper import (  # noqa: E402
    AblyDetailMetrics,
    AblyProduct,
)


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------
class FakeKeywordDB:
    """Минимум API — AblyKeywordScout-ийн хэрэглэдэг method-уудаар хязгаарлав."""

    def __init__(self, keywords: list[KeywordRow]) -> None:
        self._keywords = list(keywords)
        self.inserted: list[KeywordSearchResultInput] = []
        self.scanned_ids: list[int] = []
        self.logs: list[tuple[str, str]] = []

    def list_active_keywords(self, *, brand_id=None, limit=None) -> list[KeywordRow]:
        return [
            kw for kw in self._keywords
            if kw.is_active and (brand_id is None or kw.brand_id == brand_id or kw.brand_id is None)
        ]

    def upsert_keyword(self, *, term, brand_id=None, source="manual", is_active=True):
        for kw in self._keywords:
            if kw.normalized_term == term.strip().lower() and kw.brand_id == brand_id:
                return kw.keyword_id, False
        new_id = max((k.keyword_id for k in self._keywords), default=0) + 1
        self._keywords.append(KeywordRow(
            keyword_id=new_id, brand_id=brand_id, term=term,
            normalized_term=term.strip().lower(), source=source,
            is_active=is_active, last_scan_at=None,
        ))
        return new_id, True

    def insert_keyword_results_batch(self, results) -> int:
        self.inserted.extend(results)
        return len(results)

    def mark_keyword_scanned(self, keyword_id: int) -> None:
        self.scanned_ids.append(keyword_id)

    def log(self, level, message, source=None, context=None):
        self.logs.append((level, message))

    def fetch_one(self, *args, **kwargs):
        return (1,)


class FakeKeywordScraper:
    """`scrape_search` + `fetch_detail`-ийг scripted return утгаар буцаана."""

    def __init__(
        self,
        *,
        search_results: dict[str, list[AblyProduct]],
        detail_map: Optional[dict[str, AblyDetailMetrics]] = None,
    ) -> None:
        self.search_results = search_results
        self.detail_map = detail_map or {}
        self.search_calls: list[tuple] = []
        self.detail_calls: list[str] = []
        self.started = False
        self.closed = False

    def start(self):
        self.started = True

    def close(self):
        self.closed = True

    def scrape_search(self, keyword, *, target=300, min_price=8000,
                      max_price=108000, sorting="POPULAR", max_scroll_passes=30):
        self.search_calls.append((keyword, target, min_price, max_price, sorting))
        return list(self.search_results.get(keyword, []))

    def fetch_detail(self, product_url, *, go_back_after=True):
        self.detail_calls.append(product_url)
        return self.detail_map.get(product_url, AblyDetailMetrics())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_keyword(kid=1, term="원피스") -> KeywordRow:
    return KeywordRow(
        keyword_id=kid, brand_id=None, term=term,
        normalized_term=term.lower(), source="manual",
        is_active=True, last_scan_at=None,
    )


def _make_products(n: int, *, prefix="P") -> list[AblyProduct]:
    """N бараа үүсгэнэ. Title нь түгээмэл (no brand)."""
    out = []
    for i in range(1, n + 1):
        out.append(AblyProduct(
            url=f"https://m.a-bly.com/goods/{1000+i}/",
            title=f"plain dress {prefix}-{i}",
            price=20_000 + (i * 100),
            sno=1000 + i,
            rank=i,
            discount_rate=10 + (i % 30),
        ))
    return out


# ===========================================================================
# Tests
# ===========================================================================
def test_window_slice_and_top_n_default_window():
    """Default window (100..300) — fetched 300, top 20 хадгалагдана."""
    products = _make_products(300)
    db = FakeKeywordDB([_make_keyword()])
    # Detail map: position 100-аас цаашхи бараанд өндөр like → топ-д орох ёстой
    detail_map = {
        p.url: AblyDetailMetrics(likes=1000 + i, buying_now=20 + (i % 5))
        for i, p in enumerate(products)
    }
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map=detail_map,
    )
    agent = scout_module.AblyKeywordScout(scraper=scraper)
    agent.db = db  # инжект (load_brand-аас аль хэдийн брэндгүйгээр init хийгдсэн)

    result = agent.run()
    assert len(result.per_keyword) == 1
    kr = result.per_keyword[0]
    assert kr.fetched == 300
    assert kr.in_window == 200       # 300 - 100
    assert kr.passed_filter == 200   # all plain дизайн
    assert kr.sampled == 100         # detail_limit
    assert kr.saved == 20

    assert len(scraper.search_calls) == 1
    assert scraper.search_calls[0][0] == "원피스"
    assert len(scraper.detail_calls) == 100
    assert len(db.inserted) == 20
    assert db.scanned_ids == [1]


def test_brand_exclusion_rejects_in_filter():
    """Брэнд (нерт нэр) орсон title-ыг REJECT хийнэ."""
    products = _make_products(120)
    # window slice = items[100:300] = items[100:120] (20 ширхэг)
    # 20-ын дотор половиныг брэнд болгоё
    for i, p in enumerate(products[100:115]):
        p.title = f"Nike running shorts {i}"   # 'Nike' = brand exclusion list-д

    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map={p.url: AblyDetailMetrics(likes=10, buying_now=2) for p in products},
    )
    agent = scout_module.AblyKeywordScout(
        scraper=scraper,
        window_overrides={"final_top": 10, "detail_limit": 50},
    )
    agent.db = db

    result = agent.run()
    kr = result.per_keyword[0]
    assert kr.in_window == 20
    # 15 brand + 5 plain → passed = 5
    assert kr.passed_filter == 5
    assert "sourcing.exclude.brand" in kr.rejection_breakdown
    assert kr.rejection_breakdown["sourcing.exclude.brand"] == 15


def test_dry_run_skips_db_write():
    products = _make_products(150)
    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map={p.url: AblyDetailMetrics(likes=50, buying_now=3) for p in products},
    )
    agent = scout_module.AblyKeywordScout(scraper=scraper, dry_run=True)
    agent.db = db

    result = agent.run()
    assert result.per_keyword[0].saved > 0   # logical save count
    assert db.inserted == []                  # but no DB write
    assert db.scanned_ids == []               # mark_scanned skipped


def test_no_detail_skips_fetch_detail():
    products = _make_products(150)
    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(search_results={"원피스": products})
    agent = scout_module.AblyKeywordScout(scraper=scraper, no_detail=True)
    agent.db = db

    agent.run()
    assert scraper.detail_calls == []         # detail click огт хийгдээгүй


def test_score_orders_by_likes_then_buying():
    """Том like-тай бараа эхлэхтэй адил гарах ёстой."""
    products = _make_products(120)
    db = FakeKeywordDB([_make_keyword()])
    # Window дотор (100-120) — №110-д хамгийн өндөр like өгсөн
    detail_map = {p.url: AblyDetailMetrics(likes=10, buying_now=1) for p in products}
    detail_map[products[110].url] = AblyDetailMetrics(likes=9999, buying_now=99)
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map=detail_map,
    )
    agent = scout_module.AblyKeywordScout(
        scraper=scraper,
        window_overrides={"final_top": 5, "detail_limit": 50},
    )
    agent.db = db

    agent.run()
    assert db.inserted, "Должен хадгалсан байх"
    top1 = db.inserted[0]
    assert top1.product_url == products[110].url
    assert top1.likes == 9999
    assert top1.rank == 1


def test_explicit_keyword_terms_bypass_db_list():
    """`--keyword` CLI option-аар DB-аас бус, шууд terms ашиглана."""
    products = _make_products(150)
    db = FakeKeywordDB([])  # DB хоосон ч ажиллах ёстой
    scraper = FakeKeywordScraper(
        search_results={"셔츠": products},
        detail_map={p.url: AblyDetailMetrics(likes=5, buying_now=1) for p in products},
    )
    agent = scout_module.AblyKeywordScout(
        scraper=scraper, keyword_terms=["셔츠"],
    )
    agent.db = db

    result = agent.run()
    assert len(result.per_keyword) == 1
    assert result.per_keyword[0].term == "셔츠"
    assert scraper.search_calls[0][0] == "셔츠"


def test_empty_search_returns_no_save_with_error():
    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(search_results={})  # 원피스 → empty
    agent = scout_module.AblyKeywordScout(scraper=scraper)
    agent.db = db

    result = agent.run()
    kr = result.per_keyword[0]
    assert kr.fetched == 0
    assert kr.saved == 0
    assert kr.error == "no items returned"


def test_even_sample_when_passed_exceeds_detail_limit():
    """Window-д 200 passed item бий, detail_limit=20 → яг 20 sample."""
    products = _make_products(300)
    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map={p.url: AblyDetailMetrics(likes=i, buying_now=1)
                    for i, p in enumerate(products)},
    )
    agent = scout_module.AblyKeywordScout(
        scraper=scraper,
        window_overrides={"detail_limit": 20, "final_top": 5},
    )
    agent.db = db

    agent.run()
    assert len(scraper.detail_calls) == 20


def test_window_helper_env_override(monkeypatch):
    """`.env`-аас window param override хийгддэг эсэхийг шалгах."""
    from src.knowledge.rules import RuleEngine

    monkeypatch.setenv("ABLY_SEARCH_RANK_FROM", "50")
    monkeypatch.setenv("ABLY_SEARCH_RANK_TO", "200")
    monkeypatch.setenv("ABLY_SEARCH_FINAL_TOP", "15")

    w = RuleEngine.ably_search_window()
    assert w["rank_from"] == 50
    assert w["rank_to"] == 200
    assert w["final_top"] == 15


def test_window_helper_invalid_range_raises(monkeypatch):
    from src.knowledge.rules import RuleEngine

    monkeypatch.setenv("ABLY_SEARCH_RANK_FROM", "300")
    monkeypatch.setenv("ABLY_SEARCH_RANK_TO", "100")
    with pytest.raises(ValueError):
        RuleEngine.ably_search_window()


def test_score_breakdown_persisted_in_raw_signals():
    """`RawSignals` JSON дотор score_breakdown болон бусад signal хадгалагдана."""
    import json as _json
    products = _make_products(120)
    db = FakeKeywordDB([_make_keyword()])
    scraper = FakeKeywordScraper(
        search_results={"원피스": products},
        detail_map={p.url: AblyDetailMetrics(likes=100, buying_now=5, review_count=3)
                    for p in products},
    )
    agent = scout_module.AblyKeywordScout(scraper=scraper)
    agent.db = db
    agent.run()

    assert db.inserted
    raw = _json.loads(db.inserted[0].raw_signals)
    assert "score_breakdown" in raw
    assert set(raw["score_breakdown"].keys()) == {
        "like", "buying_now", "rank_inverse", "discount",
    }
    assert raw["like"] == 100
    assert raw["buying_now"] == 5
    assert raw["review_count"] == 3
