"""Unit tests for src.knowledge.seasonal — Season-based keyword filter."""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

import pytest

from src.knowledge.seasonal import (
    DBKeywordSource,
    Keyword,
    KeywordSource,
    Polarity,
    Season,
    SeasonalFilter,
    SeasonalTag,
    SeasonalVerdict,
    get_current_season,
    normalize,
)


# ---------------------------------------------------------------------------
# Fixtures — fake keyword source
# ---------------------------------------------------------------------------
class FakeSource:
    """In-memory keyword source for testing."""

    def __init__(self, keywords: list[Keyword]):
        self._keywords = keywords
        self.persisted: list[tuple[str, Optional[int], list[SeasonalTag]]] = []

    def list_keywords(self, season: str) -> list[Keyword]:
        return [k for k in self._keywords if k.season in (season, "All")]

    def persist_tags(
        self,
        product_url: str,
        product_id: Optional[int],
        tags: Sequence[SeasonalTag],
    ) -> int:
        self.persisted.append((product_url, product_id, list(tags)))
        return len(tags)


@pytest.fixture
def summer_kw() -> list[Keyword]:
    """Canonical summer keyword set for most tests."""
    return [
        # Include
        Keyword(1, "반팔",    "반팔",    "Summer", "Include", 1, "Top"),
        Keyword(2, "린넨",    "린넨",    "Summer", "Include", 1, "Material"),
        Keyword(3, "원피스",  "원피스",  "Summer", "Include", 1, "Dress"),
        Keyword(4, "크롭",    "크롭",    "Summer", "Include", 2, "Top"),
        Keyword(5, "반바지",  "반바지",  "Summer", "Include", 1, "Bottom"),
        # Exclude
        Keyword(10, "니트",    "니트",    "Summer", "Exclude", 2, "Top"),
        Keyword(11, "패딩",    "패딩",    "Summer", "Exclude", 1, "Outer"),
        Keyword(12, "코트",    "코트",    "Summer", "Exclude", 1, "Outer"),
        Keyword(13, "부츠",    "부츠",    "Summer", "Exclude", 2, "Other"),
        Keyword(14, "겨울",    "겨울",    "Summer", "Exclude", 1, "Other"),
        Keyword(15, "기모",    "기모",    "Summer", "Exclude", 1, "Material"),
    ]


@pytest.fixture
def sf(summer_kw):
    source = FakeSource(summer_kw)
    return SeasonalFilter(season="Summer", source=source)


# ---------------------------------------------------------------------------
# normalize()
# ---------------------------------------------------------------------------
class TestNormalize:
    def test_lowercase_ascii(self):
        assert normalize("Summer DRESS 2026") == "summer dress 2026"

    def test_collapse_whitespace(self):
        assert normalize("hi    there\n\nfoo") == "hi there foo"

    def test_korean_unchanged(self):
        assert normalize("반팔 티셔츠") == "반팔 티셔츠"

    def test_empty_input(self):
        assert normalize("") == ""
        assert normalize(None) == ""  # type: ignore


# ---------------------------------------------------------------------------
# get_current_season()
# ---------------------------------------------------------------------------
class TestSeasonInference:
    @pytest.mark.parametrize(
        "month,day,expected",
        [
            (1, 15, "Winter"),
            (2, 28, "Winter"),
            (3, 1, "Spring"),
            (4, 15, "Spring"),
            (5, 1, "Summer"),    # Korean S/S retail — 5월 full Summer
            (5, 20, "Summer"),
            (6, 1, "Summer"),
            (7, 15, "Summer"),
            (8, 31, "Summer"),
            (9, 1, "Fall"),
            (10, 15, "Fall"),
            (11, 30, "Winter"),   # F/W retail peak — 11월 Winter-д шилжилт
            (12, 1, "Winter"),
        ],
    )
    def test_season_boundaries(self, month, day, expected, monkeypatch):
        monkeypatch.delenv("SEASON_OVERRIDE", raising=False)
        now = datetime(2026, month, day)
        assert get_current_season(now) == expected

    def test_season_override(self, monkeypatch):
        monkeypatch.setenv("SEASON_OVERRIDE", "Winter")
        assert get_current_season(datetime(2026, 7, 15)) == "Winter"
        monkeypatch.setenv("SEASON_OVERRIDE", "Summer")
        assert get_current_season(datetime(2026, 1, 15)) == "Summer"


# ---------------------------------------------------------------------------
# SeasonalFilter — basic matching
# ---------------------------------------------------------------------------
class TestMatching:
    def test_pure_include(self, sf):
        tags = sf.tag("린넨 반팔 원피스 2026 SS")
        assert {t.keyword for t in tags} == {"린넨", "반팔", "원피스"}
        assert all(t.polarity == "Include" for t in tags)

    def test_pure_exclude(self, sf):
        tags = sf.tag("두꺼운 니트 스웨터 겨울용")
        assert {t.keyword for t in tags} == {"니트", "겨울"}
        assert all(t.polarity == "Exclude" for t in tags)

    def test_no_match(self, sf):
        tags = sf.tag("그냥 평범한 티셔츠")
        assert tags == []

    def test_empty_text(self, sf):
        assert sf.tag("") == []

    def test_mixed_polarities(self, sf):
        """'썸머 니트' — summer + winter keyword both present."""
        tags = sf.tag("썸머 니트 반팔 크롭")
        inc = [t for t in tags if t.polarity == "Include"]
        exc = [t for t in tags if t.polarity == "Exclude"]
        assert len(inc) == 2  # 반팔, 크롭
        assert len(exc) == 1  # 니트


# ---------------------------------------------------------------------------
# SeasonalFilter — evaluate() + verdict
# ---------------------------------------------------------------------------
class TestVerdict:
    def test_in_season_verdict(self, sf):
        v = sf.evaluate("https://ably.com/p/1", "여름 린넨 반팔 원피스")
        assert v.is_in_season is True
        assert v.is_out_of_season is False
        assert v.effective_polarity == "Include"

    def test_out_of_season_verdict(self, sf):
        v = sf.evaluate("https://ably.com/p/2", "오버핏 롱 니트 가디건")
        assert v.is_in_season is False
        assert v.is_out_of_season is True
        assert v.effective_polarity == "Exclude"

    def test_no_signal(self, sf):
        v = sf.evaluate("https://ably.com/p/3", "베이직 흰색 티셔츠")
        assert v.effective_polarity is None
        assert not v.is_in_season
        assert not v.is_out_of_season

    def test_ambiguous_resolved_by_priority(self, sf):
        """Include priority=1 (반팔) + Exclude priority=2 (니트) → Include wins."""
        v = sf.evaluate("https://ably.com/p/4", "크롭 니트 반팔")
        assert v.is_ambiguous is True
        assert v.effective_polarity == "Include"  # min(1) < min(2)

    def test_ambiguous_tied_priority_exclude_wins(self, sf):
        """Include p=1 (반팔) + Exclude p=1 (패딩) → Exclude wins (safety)."""
        v = sf.evaluate("https://ably.com/p/5", "반팔 + 겨울 패딩 점퍼")
        assert v.is_ambiguous is True
        assert v.effective_polarity == "Exclude"

    def test_as_dict(self, sf):
        v = sf.evaluate("https://ably.com/p/6", "린넨 원피스")
        d = v.as_dict()
        assert d["verdict"] == "Include"
        assert "린넨" in d["include"]
        assert "원피스" in d["include"]
        assert d["exclude"] == []


# ---------------------------------------------------------------------------
# filter_products()
# ---------------------------------------------------------------------------
class TestFilterProducts:
    def test_drop_exclude(self, sf):
        inputs = [
            ("u1", "린넨 원피스"),        # include
            ("u2", "오버핏 니트"),        # exclude
            ("u3", "베이직 티셔츠"),      # neither
        ]
        kept, dropped = sf.filter_products(inputs, drop_exclude=True)
        urls_kept = [v.product_url for v in kept]
        urls_drop = [v.product_url for v in dropped]
        assert "u1" in urls_kept and "u3" in urls_kept
        assert "u2" in urls_drop

    def test_require_include(self, sf):
        inputs = [
            ("u1", "린넨 원피스"),
            ("u2", "오버핏 니트"),
            ("u3", "베이직 티셔츠"),
        ]
        kept, dropped = sf.filter_products(inputs, require_include=True)
        assert [v.product_url for v in kept] == ["u1"]
        assert set(v.product_url for v in dropped) == {"u2", "u3"}


# ---------------------------------------------------------------------------
# Cache behavior
# ---------------------------------------------------------------------------
class TestCache:
    def test_keywords_cached(self, summer_kw):
        source = FakeSource(summer_kw)
        sf = SeasonalFilter(season="Summer", source=source)
        call_count = 0
        orig = source.list_keywords

        def counting(season):
            nonlocal call_count
            call_count += 1
            return orig(season)

        source.list_keywords = counting  # type: ignore

        sf.keywords()
        sf.keywords()
        sf.keywords()
        assert call_count == 1

    def test_keywords_refresh_forces_reload(self, summer_kw):
        source = FakeSource(summer_kw)
        sf = SeasonalFilter(season="Summer", source=source)
        call_count = 0
        orig = source.list_keywords

        def counting(season):
            nonlocal call_count
            call_count += 1
            return orig(season)

        source.list_keywords = counting  # type: ignore

        sf.keywords()
        sf.keywords(refresh=True)
        assert call_count == 2


# ---------------------------------------------------------------------------
# persist()
# ---------------------------------------------------------------------------
class TestPersist:
    def test_persist_delegates_to_source(self, sf, summer_kw):
        source = sf._source  # FakeSource
        tags = [SeasonalTag(1, "반팔", "Summer", "Include", 1, "반팔")]
        n = sf.persist("http://x", 42, tags)
        assert n == 1
        assert source.persisted == [("http://x", 42, tags)]

    def test_persist_empty(self, sf):
        assert sf.persist("http://x", None, []) == 0


# ---------------------------------------------------------------------------
# Real Ably-ish inputs (integration smoke)
# ---------------------------------------------------------------------------
class TestRealWorldKoreanProducts:
    """Бодит Ably product title-ууд ашиглан filter-ийн практик чадварыг шалгана."""

    def test_ably_samples(self, sf):
        # These are approximations of real Ably titles observed 2026-05.
        samples = [
            ("[기획,극찬,시원하게] 셔츠 스모그 심플 브이넥 롱원피스", "Include"),  # 원피스
            ("(4color) 빈티지 고급 레이스 올더 울 주름 넥니트", "Exclude"),        # 니트
            ("여름 린넨 반팔 셔츠 남자친구 핏", "Include"),                        # 여름, 린넨, 반팔
            ("가을 겨울 오버핏 롱 패딩 자켓", "Exclude"),                          # 겨울, 패딩
            ("심플 데일리 반바지", "Include"),                                    # 반바지
            ("크롭 린넨 블라우스 여름용", "Include"),                              # 크롭, 린넨, 여름(if present) — but only 크롭+린넨 in our fixture
        ]
        for text, expected in samples:
            v = sf.evaluate("http://x", text)
            assert v.effective_polarity == expected, (
                f"[{text}] expected={expected} got={v.effective_polarity} "
                f"inc={[t.keyword for t in v.include_tags]} "
                f"exc={[t.keyword for t in v.exclude_tags]}"
            )
