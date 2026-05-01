"""Brand logo + asset resolver.

Logos нь `docs/business-doc/` (gitignored) дотор хадгалагдана.
Энэ модул нь тухайн brand-ийн logo файлын path-уудыг буцаадаг.

Usage:
    from src.knowledge.brand_assets import get_brand_assets

    assets = get_brand_assets("F_BRAND")
    logo_path = assets.logo_transparent_128   # Path object
    if logo_path.exists():
        ...

Не храним бинарные данные в DB. Only path references.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ASSETS_ROOT = PROJECT_ROOT / "docs" / "business-doc"


@dataclass(frozen=True)
class BrandAssets:
    """Brand-ийн зураг+PDF-ийн path-уудын collection.

    Хэрэв file байхгүй бол path-уудыг None биш Path хэлбэрээр буцаах боловч
    эхлэхийн өмнө `.exists()`-ээр шалгах нь сайн.
    """

    brand_code: str
    brand_name_ko: str
    folder: Path

    logo_primary: Path           # Primary color logo (.png or .jpg)
    logo_transparent: Path       # Transparent bg (hi-res)
    logo_transparent_small: Path # For small UI (~90-128px)
    cover: Optional[Path]        # Cover / hero image (optional)
    icon: Optional[Path]         # Favicon / app icon (optional)
    safety_cert_pdf: Path        # 구매안전서비스이용확인증.pdf

    def has_logo(self) -> bool:
        return self.logo_primary.exists() or self.logo_transparent.exists()

    def has_safety_cert(self) -> bool:
        return self.safety_cert_pdf.exists()


# ---------------------------------------------------------------------------
# Per-brand registry
# ---------------------------------------------------------------------------

_F_BRAND_FOLDER = ASSETS_ROOT / "나무나 구매"
_M_BRAND_FOLDER = ASSETS_ROOT / "미누하 구매"


_REGISTRY: dict[str, BrandAssets] = {
    "F_BRAND": BrandAssets(
        brand_code="F_BRAND",
        brand_name_ko="나무나",
        folder=_F_BRAND_FOLDER,
        logo_primary=_F_BRAND_FOLDER / "logo.jpg",
        logo_transparent=_F_BRAND_FOLDER / "logo_tr.png",
        logo_transparent_small=_F_BRAND_FOLDER / "logo_tr_small_110.png",
        cover=_F_BRAND_FOLDER / "Cover.png",
        icon=_F_BRAND_FOLDER / "logo_main_tr_128.png",
        safety_cert_pdf=_F_BRAND_FOLDER / "구매안전서비스 이용 확인증.pdf",
    ),
    "M_BRAND": BrandAssets(
        brand_code="M_BRAND",
        brand_name_ko="미누하",
        folder=_M_BRAND_FOLDER,
        logo_primary=_M_BRAND_FOLDER / "미누하.png",
        logo_transparent=_M_BRAND_FOLDER / "minuha_logo_300x80-removebg-preview.png",
        logo_transparent_small=_M_BRAND_FOLDER / "minuha_lsmall_110.png",
        cover=None,  # No explicit cover file in men's folder
        icon=_M_BRAND_FOLDER / "미누하_icon.png",
        safety_cert_pdf=_M_BRAND_FOLDER / "구매안전서비스이용확인증.pdf",
    ),
}


@lru_cache(maxsize=8)
def get_brand_assets(brand_code: str) -> BrandAssets:
    """BrandCode (F_BRAND, M_BRAND)-оор BrandAssets буцаана.

    Raises:
        KeyError — unknown brand_code.
    """
    try:
        return _REGISTRY[brand_code.upper()]
    except KeyError as exc:
        raise KeyError(
            f"Unknown brand_code '{brand_code}'. Known: {list(_REGISTRY.keys())}"
        ) from exc


def list_available_brands() -> list[str]:
    return list(_REGISTRY.keys())


def validate_brand_assets(brand_code: str) -> dict[str, bool]:
    """Diagnostic helper — brand-ийн бүх зураг газар дээрээ байгаа эсэхийг шалгана.

    Returns a mapping `{field: exists(bool)}`.
    """
    assets = get_brand_assets(brand_code)
    return {
        "logo_primary": assets.logo_primary.exists(),
        "logo_transparent": assets.logo_transparent.exists(),
        "logo_transparent_small": assets.logo_transparent_small.exists(),
        "cover": assets.cover.exists() if assets.cover else False,
        "icon": assets.icon.exists() if assets.icon else False,
        "safety_cert_pdf": assets.safety_cert_pdf.exists(),
        "folder_exists": assets.folder.exists(),
    }
