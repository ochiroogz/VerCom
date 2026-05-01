from __future__ import annotations

from src.agents.naver_keyword_miner import (
    NaverKeywordMiner,
    PreviousNaverSignal,
    _has_social_signals,
    score_candidate,
)
from src.tools.platforms.naver_scraper import (
    NaverProductCandidate,
    parse_korean_count,
    parse_naver_detail_signals,
)


def _candidate(
    url: str,
    *,
    rank: int,
    purchase: int = 0,
    like: int = 0,
    review: int = 0,
    rating: float | None = None,
    price: int = 29_800,
) -> NaverProductCandidate:
    return NaverProductCandidate(
        keyword="반팔티",
        search_rank=rank,
        url=url,
        title=f"상품 {rank}",
        price=price,
        purchase_count=purchase,
        like_count=like,
        review_count=review,
        review_rating=rating,
    )


def test_parse_korean_counts():
    assert parse_korean_count("2,789개") == 2789
    assert parse_korean_count("1.2만") == 12000
    assert parse_korean_count("8천") == 8000
    assert parse_korean_count("30") == 30


def test_parse_detail_signals_from_visible_text():
    text = "하리보 반팔티 2,789개 구매중 찜 7,466 리뷰 231 평점 4.8"
    out = parse_naver_detail_signals(text)
    assert out["purchase_count"] == 2789
    assert out["like_count"] == 7466
    assert out["review_count"] == 231
    assert out["review_rating"] == 4.8


def test_parse_명이_찜_pattern():
    text = "배송 빠름 12,345명이 찜 리뷰 100"
    out = parse_naver_detail_signals(text)
    assert out["like_count"] == 12345


def test_parse_찜하기_pattern():
    text = "찜하기 8,200 상품평 50"
    out = parse_naver_detail_signals(text)
    assert out["like_count"] == 8200


def test_has_social_signals():
    assert _has_social_signals(_candidate("http://x", rank=1, purchase=1, like=0))
    assert _has_social_signals(_candidate("http://x", rank=1, purchase=0, like=5))
    assert not _has_social_signals(_candidate("http://x", rank=1, purchase=0, like=0))
    assert not _has_social_signals(_candidate("http://x", rank=1))


def test_deep_rank_beats_shallow_when_social_signals_dominate():
    """List rank 1 but weak social loses to rank 80 with strong 구매/찜 when ZSR on."""
    shallow = _candidate("https://shopping.naver.com/products/1", rank=1, purchase=30, like=40)
    deep = _candidate(
        "https://shopping.naver.com/products/80",
        rank=80,
        purchase=4000,
        like=15000,
        review=800,
        rating=4.9,
    )
    a = score_candidate(shallow, max_rank=100, zero_search_rank_when_social=True)
    b = score_candidate(deep, max_rank=100, zero_search_rank_when_social=True)
    assert b.final_score > a.final_score
    assert a.breakdown.search_rank_score == 0.0
    assert b.breakdown.search_rank_score == 0.0


def test_search_rank_used_when_no_social_signals():
    high_rank = _candidate("https://shopping.naver.com/products/1", rank=2)
    low_rank = _candidate("https://shopping.naver.com/products/2", rank=90)
    a = score_candidate(high_rank, max_rank=100, zero_search_rank_when_social=True)
    b = score_candidate(low_rank, max_rank=100, zero_search_rank_when_social=True)
    assert a.breakdown.search_rank_score > b.breakdown.search_rank_score


def test_purchase_and_like_outweigh_raw_search_rank():
    weak_first = _candidate("https://shopping.naver.com/products/1", rank=1, purchase=5, like=10)
    strong_later = _candidate(
        "https://shopping.naver.com/products/2",
        rank=120,
        purchase=1800,
        like=6000,
        review=450,
        rating=4.7,
    )

    a = score_candidate(weak_first, max_rank=1000)
    b = score_candidate(strong_later, max_rank=1000)

    assert b.final_score > a.final_score


def test_previous_day_growth_adds_momentum():
    current = _candidate(
        "https://shopping.naver.com/products/3",
        rank=40,
        purchase=500,
        like=900,
        review=120,
    )
    previous = PreviousNaverSignal(
        product_url=current.url,
        search_rank=90,
        purchase_count=200,
        like_count=400,
        review_count=80,
        final_score=35.0,
    )

    scored = score_candidate(current, previous=previous, max_rank=1000)

    assert scored.purchase_delta == 300
    assert scored.like_delta == 500
    assert scored.search_rank_delta == 50
    assert scored.momentum_score > 0


def test_decline_reduces_momentum():
    current = _candidate(
        "https://shopping.naver.com/products/4",
        rank=140,
        purchase=200,
        like=300,
        review=50,
    )
    previous = PreviousNaverSignal(
        product_url=current.url,
        search_rank=50,
        purchase_count=600,
        like_count=900,
        review_count=80,
        final_score=65.0,
    )

    scored = score_candidate(current, previous=previous, max_rank=1000)

    assert scored.purchase_delta == -400
    assert scored.search_rank_delta == -90
    assert scored.momentum_score < 0


class _FakeScraper:
    def __init__(self, candidates: list[NaverProductCandidate]) -> None:
        self.candidates = candidates
        self.closed = False

    def search_products(self, keyword: str, *, max_candidates: int):
        return self.candidates[:max_candidates]

    def enrich_detail(self, candidate: NaverProductCandidate):
        return candidate

    def close(self):
        self.closed = True


class _FakeDB:
    def query_dict(self, sql, params=()):
        return []

    def log(self, *args, **kwargs):
        return None


def test_run_keyword_selects_top_n_without_persisting():
    candidates = [
        _candidate("https://shopping.naver.com/products/1", rank=1, purchase=10, like=10),
        _candidate("https://shopping.naver.com/products/2", rank=2, purchase=1000, like=2000),
        _candidate("https://shopping.naver.com/products/3", rank=3, purchase=800, like=500),
    ]
    scraper = _FakeScraper(candidates)
    miner = NaverKeywordMiner(db=_FakeDB(), scraper=scraper, owns_scraper=False)

    result = miner.run_keyword("반팔티", candidate_limit=3, top_n=2, persist=False)

    assert result.candidates_found == 3
    assert result.details_scraped == 3
    assert [p.candidate.url for p in result.selected] == [
        "https://shopping.naver.com/products/2",
        "https://shopping.naver.com/products/3",
    ]
    assert [p.selected_rank for p in result.selected] == [1, 2]
