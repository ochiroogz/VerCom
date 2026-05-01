"""Knowledge module — business rules, brand context + RAG loader.

Rules нь `docs/business-knowledge/11-BUSINESS-RULES-DB.md`-оос гардаг.
Brand context нь `Brands` + `BrandPlatforms` DB хүснэгтээс + `.env`-ээс.
RAG context нь `docs/course-transcripts/_index/`-оос FAISS query (optional).

Usage:
    from src.knowledge import rules, load_brand

    brand = load_brand("F_BRAND")  # Women's pilot
    if rules.matches("sourcing.exclude.brand", product_name=p.title):
        ...
"""
from src.knowledge.rules import RuleEngine, get_rules
from src.knowledge.brands import (
    BrandContext,
    PlatformEnrollment,
    list_active_brands,
    load_brand,
    require_brand,
    resolve_default_brand,
)
from src.knowledge.brand_assets import (
    BrandAssets,
    get_brand_assets,
    list_available_brands,
    validate_brand_assets,
)
from src.knowledge.seasonal import (
    Keyword as SeasonalKeyword,
    SeasonalFilter,
    SeasonalTag,
    SeasonalVerdict,
    Season,
    Polarity,
    get_current_season,
    normalize as seasonal_normalize,
)

__all__ = [
    "RuleEngine",
    "get_rules",
    "BrandContext",
    "PlatformEnrollment",
    "load_brand",
    "list_active_brands",
    "require_brand",
    "resolve_default_brand",
    "BrandAssets",
    "get_brand_assets",
    "list_available_brands",
    "validate_brand_assets",
    "SeasonalKeyword",
    "SeasonalFilter",
    "SeasonalTag",
    "SeasonalVerdict",
    "Season",
    "Polarity",
    "get_current_season",
    "seasonal_normalize",
]
