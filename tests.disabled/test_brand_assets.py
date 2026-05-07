"""Brand asset resolver тест — paths-ууд болон registry-г шалгана.

⚠️ Эдгээр тест нь `docs/business-doc/*` байгаа гэж үзнэ. Gitignored файл
байгаа бол бодит existence-ийг шалгана; сервэр/CI дээр "MISSING" байж болно.
"""
from __future__ import annotations

import pytest

from src.knowledge.brand_assets import (
    BrandAssets,
    get_brand_assets,
    list_available_brands,
    validate_brand_assets,
)


def test_registry_contains_both_brands():
    brands = list_available_brands()
    assert "F_BRAND" in brands
    assert "M_BRAND" in brands
    assert len(brands) == 2


def test_f_brand_metadata_is_namu():
    assets = get_brand_assets("F_BRAND")
    assert assets.brand_code == "F_BRAND"
    assert assets.brand_name_ko == "나무나"
    assert "나무나 구매" in str(assets.folder)


def test_m_brand_metadata_is_minuha():
    assets = get_brand_assets("M_BRAND")
    assert assets.brand_code == "M_BRAND"
    assert assets.brand_name_ko == "미누하"
    assert "미누하 구매" in str(assets.folder)


def test_case_insensitive_lookup():
    a = get_brand_assets("f_brand")
    b = get_brand_assets("F_BRAND")
    assert a is b


def test_unknown_brand_raises_key_error():
    with pytest.raises(KeyError):
        get_brand_assets("Z_BRAND")


def test_brand_assets_is_frozen_dataclass():
    assets = get_brand_assets("F_BRAND")
    assert isinstance(assets, BrandAssets)
    with pytest.raises(Exception):
        assets.brand_code = "X_BRAND"  # type: ignore[misc]


def test_f_brand_pdf_filename_matches_business_doc():
    assets = get_brand_assets("F_BRAND")
    assert assets.safety_cert_pdf.name == "구매안전서비스 이용 확인증.pdf"


def test_m_brand_pdf_filename_matches_business_doc():
    assets = get_brand_assets("M_BRAND")
    assert assets.safety_cert_pdf.name == "구매안전서비스이용확인증.pdf"


def test_validate_returns_dict_of_booleans():
    result = validate_brand_assets("F_BRAND")
    assert isinstance(result, dict)
    assert all(isinstance(v, bool) for v in result.values())
    expected_keys = {
        "logo_primary",
        "logo_transparent",
        "logo_transparent_small",
        "cover",
        "icon",
        "safety_cert_pdf",
        "folder_exists",
    }
    assert set(result.keys()) == expected_keys


def test_f_brand_has_cover_but_m_does_not():
    f_assets = get_brand_assets("F_BRAND")
    m_assets = get_brand_assets("M_BRAND")
    assert f_assets.cover is not None
    assert m_assets.cover is None


@pytest.mark.skipif(
    not get_brand_assets("F_BRAND").folder.exists(),
    reason="business-doc folder not present (expected locally, not on CI)",
)
def test_f_brand_files_actually_exist_locally():
    result = validate_brand_assets("F_BRAND")
    assert result["folder_exists"]
    assert result["logo_primary"]
    assert result["safety_cert_pdf"]


@pytest.mark.skipif(
    not get_brand_assets("M_BRAND").folder.exists(),
    reason="business-doc folder not present (expected locally, not on CI)",
)
def test_m_brand_files_actually_exist_locally():
    result = validate_brand_assets("M_BRAND")
    assert result["folder_exists"]
    assert result["logo_primary"]
    assert result["safety_cert_pdf"]
