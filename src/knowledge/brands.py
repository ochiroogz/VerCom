"""brands.py — Brand context loader for multi-tenant agents.

Агент бүр brand-aware байх ёстой. Энэ module нь:

1. `BrandContext` — нэг brand-ийн бүх credentials, metadata-тай dataclass
2. `load_brand()` — BrandCode-оор DB + .env-аас мэдээлэл татна
3. `list_active_brands()` — идэвхтэй brand-уудыг жагсаана
4. `resolve_default_brand()` — DEFAULT_BRAND env-оос pilot brand

Usage:
    from src.knowledge.brands import load_brand

    brand = load_brand("F_BRAND")
    print(brand.ably_username)  # From .env
    print(brand.brand_id)        # From DB
    print(brand.platforms)       # BrandPlatforms rows
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class PlatformEnrollment:
    """Нэг brand × нэг platform-ийн enrollment status."""
    platform: str
    entry_status: str       # 'Planned', 'Applied', 'Live', etc.
    priority_rank: Optional[int] = None
    seller_id: Optional[str] = None
    live_since: Optional[str] = None


@dataclass(slots=True)
class BrandContext:
    """Bundle of static + runtime info for a single brand."""

    # From DB (Brands table)
    brand_id: int
    brand_code: str                     # 'F_BRAND' / 'M_BRAND'
    brand_name: str
    target_gender: str                  # 'men' | 'women' | 'unisex'
    company_name: Optional[str] = None
    business_reg_no: Optional[str] = None
    tax_type: Optional[str] = None
    youth_exempt: bool = False
    bank_name: Optional[str] = None
    smart_store_url: Optional[str] = None
    status: str = "Active"

    # From DB (BrandPlatforms)
    platforms: list[PlatformEnrollment] = field(default_factory=list)

    # From .env (credentials) — lazy-load on demand to avoid premature env reads
    _env_prefix: str = ""

    # ------------------------------------------------------------------ #
    # Credential accessors (lazy, never logged)
    # ------------------------------------------------------------------ #
    def _env(self, key: str) -> Optional[str]:
        """Read BRAND_{CODE}_{KEY} env var.

        Хоосон утгыг (`""`) `None` гэж үзнэ — тохиргоогүй credential-тэй
        ижил утгатай.
        """
        full_key = f"{self._env_prefix}_{key}"
        val = os.getenv(full_key)
        if val is None or val == "":
            logger.debug("Env var {} not set for brand {}", full_key, self.brand_code)
            return None
        return val

    def credentials(self, platform: str) -> tuple[Optional[str], Optional[str]]:
        """Return (username, password) for platform. None if not configured."""
        platform_upper = platform.upper().replace("-", "_")
        return (
            self._env(f"{platform_upper}_USERNAME"),
            self._env(f"{platform_upper}_PASSWORD"),
        )

    # Convenience properties for common platforms
    @property
    def ably_username(self) -> Optional[str]:
        return self._env("ABLY_USERNAME")

    @property
    def ably_password(self) -> Optional[str]:
        return self._env("ABLY_PASSWORD")

    @property
    def smartstore_username(self) -> Optional[str]:
        return self._env("SMARTSTORE_USERNAME")

    @property
    def categories(self) -> list[str]:
        """Scraping categories for primary platform (Ably for F, Hiver for M)."""
        # Brand-specific category key
        primary = "ABLY" if self.target_gender == "women" else "HIVER"
        raw = self._env(f"{primary}_CATEGORIES") or ""
        return [c.strip() for c in raw.split(",") if c.strip()]

    # ------------------------------------------------------------------ #
    # Inspection
    # ------------------------------------------------------------------ #
    def has_platform(self, platform: str, *, live_only: bool = False) -> bool:
        for p in self.platforms:
            if p.platform == platform:
                if live_only:
                    return p.entry_status == "Live"
                return True
        return False

    def platforms_live(self) -> list[str]:
        return [p.platform for p in self.platforms if p.entry_status == "Live"]

    def platforms_by_priority(self) -> list[PlatformEnrollment]:
        return sorted(
            [p for p in self.platforms if p.priority_rank is not None],
            key=lambda p: p.priority_rank or 999,
        )

    def __repr__(self) -> str:
        return (f"BrandContext(code={self.brand_code!r}, name={self.brand_name!r}, "
                f"gender={self.target_gender!r}, platforms={len(self.platforms)})")


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------
def _fetch_brand_row(brand_code: str):
    """DB-аас brand row-ыг татна. Import-ыг lazy хийснээр test-д stub боломж өгнө."""
    from src.db import get_db
    db = get_db()
    row = db.fetch_one(
        """
        SELECT BrandID, BrandCode, BrandName, TargetGender, CompanyName,
               BusinessRegNo, TaxType, YouthExempt, BankName, SmartStoreURL, Status
          FROM Brands
         WHERE BrandCode = ?
        """,
        (brand_code,),
    )
    return row


def _fetch_brand_platforms(brand_id: int) -> list[PlatformEnrollment]:
    from src.db import get_db
    db = get_db()
    rows = db.fetch_all(
        """
        SELECT Platform, EntryStatus, PriorityRank, SellerID, LiveSince
          FROM BrandPlatforms
         WHERE BrandID = ?
         ORDER BY COALESCE(PriorityRank, 999)
        """,
        (brand_id,),
    )
    return [
        PlatformEnrollment(
            platform=r[0],
            entry_status=r[1],
            priority_rank=r[2],
            seller_id=r[3],
            live_since=str(r[4]) if r[4] else None,
        )
        for r in rows
    ]


@lru_cache(maxsize=16)
def load_brand(brand_code: str) -> BrandContext:
    """Load a brand context by code. Cached (per process)."""
    row = _fetch_brand_row(brand_code)
    if row is None:
        raise ValueError(f"Brand {brand_code!r} not found in Brands table. "
                         f"Ensure schema migration applied + seed data inserted.")

    env_prefix = _env_prefix_for(brand_code)

    brand = BrandContext(
        brand_id=int(row[0]),
        brand_code=row[1],
        brand_name=row[2],
        target_gender=row[3],
        company_name=row[4],
        business_reg_no=row[5],
        tax_type=row[6],
        youth_exempt=bool(row[7]),
        bank_name=row[8],
        smart_store_url=row[9],
        status=row[10],
        _env_prefix=env_prefix,
    )
    brand.platforms = _fetch_brand_platforms(brand.brand_id)
    logger.debug("Loaded {}", brand)
    return brand


def _env_prefix_for(brand_code: str) -> str:
    """F_BRAND → BRAND_F  |  M_BRAND → BRAND_M  (.env key prefix)."""
    # Brand code conventions: "{LETTER}_BRAND" (single letter)
    if brand_code.endswith("_BRAND"):
        letter = brand_code[:-len("_BRAND")]
        return f"BRAND_{letter}"
    # Fallback: use full code
    return f"BRAND_{brand_code}"


def list_active_brands() -> list[BrandContext]:
    """All Status='Active' brands."""
    from src.db import get_db
    db = get_db()
    rows = db.fetch_all(
        "SELECT BrandCode FROM Brands WHERE Status = 'Active' ORDER BY BrandCode"
    )
    return [load_brand(r[0]) for r in rows]


def resolve_default_brand() -> BrandContext:
    """Return DEFAULT_BRAND from env (pilot mode fallback)."""
    code = os.getenv("DEFAULT_BRAND", "F_BRAND")
    return load_brand(code)


# ---------------------------------------------------------------------------
# Utility — guard that all agent entry points receive a brand
# ---------------------------------------------------------------------------
def require_brand(brand: Optional[BrandContext | str]) -> BrandContext:
    """Normalize agent inputs.

    Accepts:
    - None → resolve_default_brand() (pilot mode)
    - str (BrandCode) → load_brand()
    - BrandContext → passthrough
    """
    if brand is None:
        return resolve_default_brand()
    if isinstance(brand, str):
        return load_brand(brand)
    return brand
