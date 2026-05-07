"""Unit tests for keyword_miner tokenizer + heuristics."""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure scripts/ is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import keyword_miner as km  # noqa: E402


class TestTokenizer:
    def test_basic_korean(self):
        out = set(km.tokens_from("여름 린넨 반팔 원피스"))
        assert "여름" in out
        assert "린넨" in out
        assert "반팔" in out
        assert "원피스" in out

    def test_latin_and_digits_ignored(self):
        out = set(km.tokens_from("Summer 2026 반팔 Top"))
        assert "반팔" in out
        assert "2026" not in out
        assert "Summer" not in out

    def test_sliding_window_produces_sub_and_full(self):
        """3-char '원피스' → tokenizer shows '원피', '피스', '원피스'."""
        out = set(km.tokens_from("원피스"))
        assert "원피스" in out
        assert "원피" in out
        assert "피스" in out

    def test_stopwords_filtered(self):
        out = set(km.tokens_from("블랙 화이트 제품 반팔"))
        assert "블랙" not in out
        assert "화이트" not in out
        assert "제품" not in out
        assert "반팔" in out

    def test_empty(self):
        assert list(km.tokens_from("")) == []
        assert list(km.tokens_from(None)) == []  # type: ignore

    def test_punctuation_delimits_blocks(self):
        """ '가디건/니트' should yield both but not '가디건니트'. """
        out = set(km.tokens_from("가디건/니트"))
        assert "가디건" in out
        assert "니트" in out
        # Arithmetic union shouldn't bridge across the slash:
        assert "건니" not in out
        assert "건니트" not in out


class TestPolaritySuggester:
    def test_summer_marker(self):
        assert km.suggest_polarity("여름반팔") == "Include"
        assert km.suggest_polarity("썸머원피스") == "Include"

    def test_summer_material(self):
        assert km.suggest_polarity("린넨블라우스") == "Include"
        assert km.suggest_polarity("쉬폰드레스") == "Include"

    def test_winter_outer(self):
        assert km.suggest_polarity("롱패딩") == "Exclude"
        assert km.suggest_polarity("다운자켓") == "Exclude"

    def test_winter_material(self):
        assert km.suggest_polarity("기모바지") == "Exclude"
        assert km.suggest_polarity("울코트") == "Exclude"

    def test_neutral_returns_none(self):
        assert km.suggest_polarity("티셔츠") is None
        assert km.suggest_polarity("바지") is None
        assert km.suggest_polarity("잼") is None
