"""Unit tests for src.knowledge.brands — BrandContext loader + env mapping."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any, Optional

import pytest

# Conftest-д stubs суулгагдсан
from src.knowledge.brands import (
    BrandContext,
    PlatformEnrollment,
    _env_prefix_for,
    require_brand,
)
import src.knowledge.brands as brands_module


# ---------------------------------------------------------------------------
# _env_prefix_for — pure function
# ---------------------------------------------------------------------------
class TestEnvPrefix:
    def test_f_brand(self):
        assert _env_prefix_for("F_BRAND") == "BRAND_F"

    def test_m_brand(self):
        assert _env_prefix_for("M_BRAND") == "BRAND_M"

    def test_full_code_fallback(self):
        assert _env_prefix_for("CUSTOM") == "BRAND_CUSTOM"


# ---------------------------------------------------------------------------
# BrandContext — credential accessors
# ---------------------------------------------------------------------------
class TestBrandContextEnv:
    def test_ably_credentials(self, monkeypatch):
        monkeypatch.setenv("BRAND_F_ABLY_USERNAME", "user_f@example.com")
        monkeypatch.setenv("BRAND_F_ABLY_PASSWORD", "secret-f")

        brand = BrandContext(
            brand_id=1, brand_code="F_BRAND", brand_name="WomenBrand",
            target_gender="women", _env_prefix="BRAND_F",
        )
        user, pwd = brand.credentials("ably")
        assert user == "user_f@example.com"
        assert pwd == "secret-f"

    def test_credentials_not_set(self, monkeypatch):
        monkeypatch.delenv("BRAND_M_HIVER_USERNAME", raising=False)
        brand = BrandContext(
            brand_id=2, brand_code="M_BRAND", brand_name="MenBrand",
            target_gender="men", _env_prefix="BRAND_M",
        )
        user, pwd = brand.credentials("hiver")
        assert user is None
        assert pwd is None

    def test_brand_isolation(self, monkeypatch):
        """Brand F-ийн credentials Brand M-д leak хийж болохгүй."""
        monkeypatch.setenv("BRAND_F_ABLY_USERNAME", "f-user")
        monkeypatch.setenv("BRAND_M_ABLY_USERNAME", "m-user")

        brand_f = BrandContext(brand_id=1, brand_code="F_BRAND",
                               brand_name="F", target_gender="women",
                               _env_prefix="BRAND_F")
        brand_m = BrandContext(brand_id=2, brand_code="M_BRAND",
                               brand_name="M", target_gender="men",
                               _env_prefix="BRAND_M")

        assert brand_f.ably_username == "f-user"
        assert brand_m.ably_username == "m-user"

    def test_categories_per_gender(self, monkeypatch):
        monkeypatch.setenv("BRAND_F_ABLY_CATEGORIES", "원피스,상의,아우터")
        monkeypatch.setenv("BRAND_M_HIVER_CATEGORIES", "상의,바지,아우터")

        f = BrandContext(brand_id=1, brand_code="F_BRAND", brand_name="F",
                         target_gender="women", _env_prefix="BRAND_F")
        m = BrandContext(brand_id=2, brand_code="M_BRAND", brand_name="M",
                         target_gender="men", _env_prefix="BRAND_M")

        assert f.categories == ["원피스", "상의", "아우터"]
        assert m.categories == ["상의", "바지", "아우터"]


# ---------------------------------------------------------------------------
# BrandContext — platform enrollment
# ---------------------------------------------------------------------------
class TestBrandPlatforms:
    def _make_brand(self, platforms):
        b = BrandContext(brand_id=1, brand_code="F_BRAND", brand_name="F",
                         target_gender="women", _env_prefix="BRAND_F")
        b.platforms = platforms
        return b

    def test_has_platform(self):
        b = self._make_brand([
            PlatformEnrollment("ably", "Live", priority_rank=1),
            PlatformEnrollment("brandi", "Planned", priority_rank=2),
        ])
        assert b.has_platform("ably") is True
        assert b.has_platform("zigzag") is False

    def test_has_platform_live_only(self):
        b = self._make_brand([
            PlatformEnrollment("ably", "Live"),
            PlatformEnrollment("brandi", "Planned"),
        ])
        assert b.has_platform("ably", live_only=True) is True
        assert b.has_platform("brandi", live_only=True) is False

    def test_platforms_live(self):
        b = self._make_brand([
            PlatformEnrollment("ably", "Live"),
            PlatformEnrollment("brandi", "Planned"),
            PlatformEnrollment("smartstore", "Live"),
        ])
        live = b.platforms_live()
        assert set(live) == {"ably", "smartstore"}

    def test_platforms_by_priority(self):
        b = self._make_brand([
            PlatformEnrollment("zigzag", "Planned", priority_rank=3),
            PlatformEnrollment("ably", "Live", priority_rank=1),
            PlatformEnrollment("brandi", "Planned", priority_rank=2),
        ])
        ordered = b.platforms_by_priority()
        assert [p.platform for p in ordered] == ["ably", "brandi", "zigzag"]


# ---------------------------------------------------------------------------
# load_brand — mocked DB fetch
# ---------------------------------------------------------------------------
class TestLoadBrand:
    def test_load_brand_happy(self, monkeypatch):
        # _fetch_brand_row-ийг mock
        fake_row = (
            42, "F_BRAND", "SampleWomen", "women",
            "SampleCompanyLLC", "***-**-****1234", "간이",
            False, "국민은행", "https://smartstore.naver.com/sample", "Active",
        )
        monkeypatch.setattr(brands_module, "_fetch_brand_row",
                            lambda code: fake_row if code == "F_BRAND" else None)
        monkeypatch.setattr(brands_module, "_fetch_brand_platforms",
                            lambda bid: [
                                PlatformEnrollment("ably", "Live", priority_rank=1),
                            ])
        # Clear cache
        brands_module.load_brand.cache_clear()

        brand = brands_module.load_brand("F_BRAND")
        assert brand.brand_id == 42
        assert brand.brand_name == "SampleWomen"
        assert brand.target_gender == "women"
        assert brand.tax_type == "간이"
        assert brand.youth_exempt is False
        assert len(brand.platforms) == 1

    def test_load_brand_not_found(self, monkeypatch):
        monkeypatch.setattr(brands_module, "_fetch_brand_row", lambda code: None)
        brands_module.load_brand.cache_clear()
        with pytest.raises(ValueError, match="not found"):
            brands_module.load_brand("UNKNOWN")


# ---------------------------------------------------------------------------
# require_brand — normalization
# ---------------------------------------------------------------------------
class TestRequireBrand:
    def test_passthrough_brand_context(self):
        brand = BrandContext(brand_id=1, brand_code="F_BRAND", brand_name="F",
                             target_gender="women")
        result = require_brand(brand)
        assert result is brand

    def test_from_string(self, monkeypatch):
        # Mock load_brand
        fake = BrandContext(brand_id=7, brand_code="M_BRAND", brand_name="M",
                            target_gender="men")
        monkeypatch.setattr(brands_module, "load_brand", lambda code: fake)
        result = require_brand("M_BRAND")
        assert result is fake

    def test_none_uses_default(self, monkeypatch):
        fake = BrandContext(brand_id=1, brand_code="F_BRAND", brand_name="F",
                            target_gender="women")
        monkeypatch.setattr(brands_module, "resolve_default_brand", lambda: fake)
        result = require_brand(None)
        assert result is fake
