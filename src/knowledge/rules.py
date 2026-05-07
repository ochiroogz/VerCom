"""rules.py — Business rule engine.

Course-аас гаргаж авсан actionable rules-ийг Python-оос хэрэгжүүлэх хялбар
layer. 2 түвшинтэй:

1. **Declarative rules** — Doc-оос parse хийсэн metadata (ID, category,
   condition text, action text). Хүний унших form-д `11-BUSINESS-RULES-DB.md`
   байх ба энд reference-г programмын дагуу хадгална.

2. **Executable predicates** — Python-аар шууд бичсэн функцүүд
   (e.g., sourcing brand exclusion). Эдгээрийг ID-гаар дуудна:
   `rules.matches("sourcing.exclude.brand", product_name="...")`.

Зорилго:
- Agent-ууд decision logic-ийг **ground truth**-тай холбосон байх.
- Rule өөрчлөгдсөн тохиолдолд doc-оос автоматаар синхрон (post-MVP).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable, Dict, Optional

# ---------------------------------------------------------------------------
# Rule registry: hard-coded "executable" rules (Phase 1.5)
# ---------------------------------------------------------------------------
# Нарийн үйл ажиллагаатай predicates-ийг энэ модулд шууд бичнэ.
# Doc-оос rule-ийг parse хийх version нь Phase 2-д орно.

BRAND_EXCLUSION_LIST = [
    # Course Week 1-д дурдагдсан гол брэндүүд + well-known Korean/EU брэнд
    "어그", "UGG",
    "폴로", "POLO", "Polo",
    "라코스테", "Lacoste", "LACOSTE",
    "버버리", "Burberry",
    "구찌", "Gucci",
    "나이키", "Nike",
    "아디다스", "Adidas",
    "퓨마", "Puma",
    "무신사", "Musinsa",  # multibrand platform
    "커버낫", "Covernat",
    "디스이즈네버댓", "ThisIsNeverThat",
]

DETAIL_PATTERNS = [
    # Logo, lettering, printing нь explicit signal
    r"로고",
    r"레터링",
    r"프린팅",
    r"\bprint\b",
    r"\blogo\b",
    r"그래픽",
    r"캐릭터",
]

SINSANG_SALE_TAGS = ["세일", "SALE", "재고떨이", "특가"]


# ---------------------------------------------------------------------------
# Ably keyword search window (Course-derived white-space rule, 2026-05-02)
# ---------------------------------------------------------------------------
# `sourcing.ably.search_window` — Эхний 100 нь хэт өрсөлдөөнтэй, бидний орох
# орон зай байхгүй. Rank 100-300 нь хангалттай эрэлттэй боловч white-space-тэй.
ABLY_SEARCH_WINDOW = {
    "rank_from": 100,           # Эхлэх raw rank (skip top)
    "rank_to": 300,             # Дуусах raw rank
    "detail_limit": 100,        # Window дотор detail click хийх дээд тоо
    "final_top": 20,            # Эцсийн KeywordSearchResults-д хадгалах
    "min_price": 8_000,         # Server-side URL filter (KRW)
    "max_price": 108_000,       # Server-side URL filter (KRW)
}


# ---------------------------------------------------------------------------
# Pricing progression table (Course §2)
# ---------------------------------------------------------------------------
PRICING_STEPS = [
    # (multiplier, label, activation_condition)
    (2.0, "step.1_start", "New SKU"),
    (2.2, "step.2_daily_1+", "Daily sales ≥ 1 for 7 days"),
    (2.5, "step.3_ranked", "Entered platform ranking"),
    (2.7, "step.4_stable", "Stable rank 200-500"),
    (3.0, "step.5_top100", "Stable top 100"),
    (4.0, "step.6_hero", "Hero product, perfect metrics"),
]

MIN_SELLING_PRICE_LOW_COST = 24_800   # 원가 ≤ 10,000 → min 24,800
LOW_COST_THRESHOLD = 10_000

# `sourcing.cost_ratio` doc rule: market_price >= 70,000 → target_cost <= 30,000.
# i.e. retail-аас cost-ийн харьцаа >= 2.33x. Course-аас derive хийсэн default.
SOURCING_RETAIL_THRESHOLD = 70_000
SOURCING_COST_LIMIT = 30_000

# `pricing.market_deviation` doc rule: price > market_avg × 1.5 → WARN.
# KnowledgeGate-д энэ нь WARN биш REJECT болгоно (1-5 winner-ийг strict
# хадгалах шаардлагатай тул false positive нь pivot loop-ийн input).
MARKET_DEVIATION_RATIO = 1.5


# ---------------------------------------------------------------------------
# Tag trigger thresholds (Course §7)
# ---------------------------------------------------------------------------
TAG_TRIGGERS = {
    "same_day_ship": {   # [당일출고]
        "tag": "[당일출고]",
        "min_daily_sales": 2,
        "min_stock_days": 2,
    },
    "order_flood": {     # [주문폭주]
        "tag": "[주문폭주]",
        "min_reviews": 5,
    },
    "self_made": {       # [자체제작]
        "tag": "[자체제작]",
        "min_continuous_sales_days": 30,
        "requires_rebranding": True,
    },
}


# ---------------------------------------------------------------------------
# Penalty SLA (Course §6)
# ---------------------------------------------------------------------------
PENALTY_SLA = {
    "ship_delay_business_days_max": 3,
    "ship_delay_warning_at_business_days": 2.5,
    "cs_inapp_hours_max": 24,
    "cs_inapp_warning_at_hours": 20,
    "cs_platform_talk_max_hours": 24,      # сesame day ideal
    "cs_platform_talk_urgent_at_hours": 6,
}


# ---------------------------------------------------------------------------
# RuleEngine
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class RuleResult:
    rule_id: str
    passed: bool
    reason: str
    data: Optional[Dict[str, Any]] = None


class RuleEngine:
    """Хялбар in-memory rule evaluator.

    Agent-ууд `rules.matches(rule_id, **ctx)` гэж дуудна.
    - True / False буцаана (executable predicate бол)
    - Declarative rule бол `rules.describe(rule_id)`-аар meta мэдээлэл авна
    """

    # ---------------- SOURCING (§1) -------------------------------------- #
    @staticmethod
    def matches_sourcing_brand(product_name: str, brand: Optional[str] = None) -> RuleResult:
        hay = f"{product_name or ''} {brand or ''}".lower()
        for needle in BRAND_EXCLUSION_LIST:
            if needle.lower() in hay:
                return RuleResult(
                    "sourcing.exclude.brand", True,
                    f"brand '{needle}' detected", {"matched": needle},
                )
        return RuleResult("sourcing.exclude.brand", False, "no brand match")

    @staticmethod
    def matches_sourcing_detailed(product_name: str, description: str = "") -> RuleResult:
        hay = f"{product_name or ''} {description or ''}"
        for pat in DETAIL_PATTERNS:
            if re.search(pat, hay, re.IGNORECASE):
                return RuleResult(
                    "sourcing.exclude.detailed", True,
                    f"detail pattern '{pat}' matched", {"pattern": pat},
                )
        return RuleResult("sourcing.exclude.detailed", False, "no detail pattern match")

    @staticmethod
    def matches_sinsang_sale_tag(tags: Optional[list[str]]) -> RuleResult:
        if not tags:
            return RuleResult("sourcing.exclude.sinsang_sale", False, "no tags")
        for t in tags:
            if any(bad in t for bad in SINSANG_SALE_TAGS):
                return RuleResult(
                    "sourcing.exclude.sinsang_sale", True,
                    f"sale tag '{t}'", {"tag": t},
                )
        return RuleResult("sourcing.exclude.sinsang_sale", False, "no sale tag")

    @staticmethod
    def sourcing_pass(product_name: str, description: str = "",
                      brand: Optional[str] = None,
                      tags: Optional[list[str]] = None) -> tuple[bool, list[str]]:
        """High-level helper — SourcingFilter agent-аас шууд дуудна.

        Returns (passed, reasons_if_rejected).
        """
        reasons: list[str] = []
        for r in (
            RuleEngine.matches_sourcing_brand(product_name, brand),
            RuleEngine.matches_sourcing_detailed(product_name, description),
            RuleEngine.matches_sinsang_sale_tag(tags),
        ):
            if r.passed:
                reasons.append(f"{r.rule_id}: {r.reason}")
        return (not reasons), reasons

    # ------- KnowledgeGate strict gates (Phase 2A.0) -------------------- #
    @staticmethod
    def cost_ratio_gate(
        retail: float,
        cost: float,
        *,
        retail_threshold: int = SOURCING_RETAIL_THRESHOLD,
        cost_limit: int = SOURCING_COST_LIMIT,
    ) -> RuleResult:
        """`sourcing.cost_ratio` — Course rule: retail >= 70k бол cost <= 30k.

        70k гадуур барааны хувьд cost нь 30k-аас доош байх ёстой
        (margin guard). Энэ threshold доош retail-тэй бараа дээр rule
        идэвхгүй (passed=False гэдэг нь "rule did not fire", REJECT биш).
        """
        try:
            retail_f = float(retail or 0)
            cost_f = float(cost or 0)
        except (TypeError, ValueError):
            return RuleResult("sourcing.cost_ratio", False, "invalid input")
        if retail_f <= 0 or cost_f <= 0:
            return RuleResult("sourcing.cost_ratio", False, "missing pricing inputs")
        if retail_f < retail_threshold:
            return RuleResult(
                "sourcing.cost_ratio", False,
                f"retail {retail_f:,.0f} < threshold {retail_threshold:,} → rule N/A",
                {"retail": retail_f, "cost": cost_f},
            )
        if cost_f > cost_limit:
            ratio = retail_f / cost_f if cost_f > 0 else None
            return RuleResult(
                "sourcing.cost_ratio", True,
                f"retail {retail_f:,.0f} ≥ {retail_threshold:,} but cost "
                f"{cost_f:,.0f} > {cost_limit:,} (ratio {ratio:.2f}x < target)",
                {"retail": retail_f, "cost": cost_f, "ratio": ratio,
                 "cost_limit": cost_limit},
            )
        return RuleResult(
            "sourcing.cost_ratio", False,
            f"cost {cost_f:,.0f} ≤ limit {cost_limit:,} (within target)",
            {"retail": retail_f, "cost": cost_f},
        )

    @staticmethod
    def market_deviation_gate(
        price: float,
        keyword_median: Optional[float],
        *,
        ratio: float = MARKET_DEVIATION_RATIO,
    ) -> RuleResult:
        """`pricing.market_deviation` — price > median × 1.5 бол REJECT.

        Median байхгүй (нэг л sample) бол rule N/A (passed=False). Median
        нь KnowledgeGate-аас keyword-level pre-aggregation-аар ирнэ.
        """
        if keyword_median is None or keyword_median <= 0:
            return RuleResult(
                "pricing.market_deviation", False, "no keyword median context"
            )
        try:
            price_f = float(price or 0)
            median_f = float(keyword_median)
        except (TypeError, ValueError):
            return RuleResult("pricing.market_deviation", False, "invalid input")
        if price_f <= 0:
            return RuleResult(
                "pricing.market_deviation", False, "missing price"
            )
        threshold = median_f * ratio
        if price_f > threshold:
            return RuleResult(
                "pricing.market_deviation", True,
                f"price {price_f:,.0f} > median {median_f:,.0f} × {ratio} "
                f"= {threshold:,.0f} → outlier",
                {"price": price_f, "median": median_f, "threshold": threshold},
            )
        return RuleResult(
            "pricing.market_deviation", False,
            f"price {price_f:,.0f} within {ratio}× median {median_f:,.0f}",
            {"price": price_f, "median": median_f},
        )

    @staticmethod
    def season_gate(
        product_text: str,
        season: Optional[str] = None,
    ) -> RuleResult:
        """`sourcing.season_match` — out-of-season хувцас бол REJECT.

        `seasonal.SeasonalFilter`-ийг wrap хийнэ. Effective polarity нь
        'Exclude' бол REJECT (passed=True). 'Include' эсвэл no match бол
        N/A (passed=False — i.e. rule did not fire). Ambiguous case-д
        SeasonalVerdict-ийн safety-first rule-аар Exclude хүлээн авна.
        """
        text = (product_text or "").strip()
        if not text:
            return RuleResult("sourcing.season_match", False, "no product text")
        try:
            from src.knowledge.seasonal import SeasonalFilter, get_current_season
        except Exception as exc:  # noqa: BLE001
            return RuleResult(
                "sourcing.season_match", False,
                f"SeasonalFilter unavailable: {exc}",
            )
        try:
            sf = SeasonalFilter(season=season or get_current_season())
            verdict = sf.evaluate("", text)
        except Exception as exc:  # noqa: BLE001
            return RuleResult(
                "sourcing.season_match", False,
                f"seasonal evaluate failed: {exc}",
            )
        if verdict.effective_polarity == "Exclude":
            ex_keywords = [t.keyword for t in verdict.exclude_tags][:3]
            return RuleResult(
                "sourcing.season_match", True,
                f"out-of-season ({verdict.season}): matched {ex_keywords}",
                {"season": verdict.season,
                 "exclude": ex_keywords,
                 "include": [t.keyword for t in verdict.include_tags][:3]},
            )
        return RuleResult(
            "sourcing.season_match", False,
            (f"in-season ({verdict.season})" if verdict.is_in_season
             else f"no seasonal signal ({verdict.season})"),
            {"season": verdict.season,
             "include": [t.keyword for t in verdict.include_tags][:3]},
        )

    @staticmethod
    def ably_search_window(env_overrides: Optional[Dict[str, int]] = None
                           ) -> Dict[str, int]:
        """`sourcing.ably.search_window` — Ably keyword search-ийн window config.

        Defaults are course-derived (rank 100-300 white-space). `.env`-ээс
        override-лах боломжтой:
            ABLY_SEARCH_RANK_FROM, ABLY_SEARCH_RANK_TO,
            ABLY_SEARCH_DETAIL_LIMIT, ABLY_SEARCH_FINAL_TOP,
            ABLY_SEARCH_MIN_PRICE,   ABLY_SEARCH_MAX_PRICE
        """
        import os
        result = dict(ABLY_SEARCH_WINDOW)
        env_map = {
            "rank_from":    "ABLY_SEARCH_RANK_FROM",
            "rank_to":      "ABLY_SEARCH_RANK_TO",
            "detail_limit": "ABLY_SEARCH_DETAIL_LIMIT",
            "final_top":    "ABLY_SEARCH_FINAL_TOP",
            "min_price":    "ABLY_SEARCH_MIN_PRICE",
            "max_price":    "ABLY_SEARCH_MAX_PRICE",
        }
        for key, env_name in env_map.items():
            raw = os.getenv(env_name)
            if raw is not None and raw.strip():
                try:
                    result[key] = int(raw)
                except ValueError:
                    pass  # ignore malformed env, keep default
        if env_overrides:
            result.update({k: v for k, v in env_overrides.items() if v is not None})
        # Sanity guards
        if result["rank_from"] >= result["rank_to"]:
            raise ValueError(
                f"ABLY_SEARCH_RANK_FROM ({result['rank_from']}) must be < "
                f"ABLY_SEARCH_RANK_TO ({result['rank_to']})"
            )
        if result["min_price"] >= result["max_price"]:
            raise ValueError(
                f"ABLY_SEARCH_MIN_PRICE ({result['min_price']}) must be < "
                f"ABLY_SEARCH_MAX_PRICE ({result['max_price']})"
            )
        return result

    # ---------------- PRICING (§2) --------------------------------------- #
    @staticmethod
    def suggest_price_step(
        cost: float, current_price: float, daily_sales_7d_avg: float,
        rank: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Next pricing step-ийг зөвлөнө (2x → 4x progression)."""
        current_mult = current_price / cost if cost > 0 else 0.0

        # Minimum selling price guard (cost ≤ 10,000)
        if cost <= LOW_COST_THRESHOLD and current_price < MIN_SELLING_PRICE_LOW_COST:
            return {
                "rule_id": "pricing.min_low_cost",
                "current_multiplier": current_mult,
                "suggested_multiplier": None,
                "suggested_price": MIN_SELLING_PRICE_LOW_COST,
                "reason": f"원가 {cost:,.0f}원 ≤ {LOW_COST_THRESHOLD:,} → min selling price "
                          f"{MIN_SELLING_PRICE_LOW_COST:,} (역마진 방지)",
                "severity": "HIGH",
            }

        # 2x stuck + 0 sales → upsell trigger
        if abs(current_mult - 2.0) < 0.05 and daily_sales_7d_avg == 0:
            return {
                "rule_id": "pricing.stuck_at_2x",
                "current_multiplier": current_mult,
                "suggested_multiplier": None,
                "suggested_price": None,
                "reason": "2x 가격 고정 + 판매 0 → sales skill 문제, upselling 도입 필요",
                "severity": "MEDIUM",
            }

        # Step progression suggestion
        next_mult = None
        next_label = None
        if daily_sales_7d_avg >= 5 and current_mult < 4.0:
            # Spike → bump step
            for m, label, _ in PRICING_STEPS:
                if m > current_mult + 0.1:
                    next_mult, next_label = m, label
                    break
        if next_mult is None:
            return {
                "rule_id": "pricing.hold",
                "current_multiplier": current_mult,
                "suggested_multiplier": current_mult,
                "suggested_price": current_price,
                "reason": "Хүлээх — sales velocity хангалтгүй",
                "severity": "INFO",
            }
        return {
            "rule_id": f"pricing.{next_label}",
            "current_multiplier": current_mult,
            "suggested_multiplier": next_mult,
            "suggested_price": cost * next_mult,
            "reason": f"Sales ≥ 5/day → lift {current_mult:.1f}x → {next_mult:.1f}x",
            "severity": "LOW",
        }

    # ---------------- TAG TRIGGERS (§7) ---------------------------------- #
    @staticmethod
    def tag_suggestions(
        daily_sales: float, stock_days: float, reviews: int,
        continuous_sales_days: int, rebranding_done: bool = False,
    ) -> list[str]:
        suggestions: list[str] = []
        sd = TAG_TRIGGERS["same_day_ship"]
        if daily_sales >= sd["min_daily_sales"] and stock_days >= sd["min_stock_days"]:
            suggestions.append(sd["tag"])
        of = TAG_TRIGGERS["order_flood"]
        if reviews >= of["min_reviews"]:
            suggestions.append(of["tag"])
        sm = TAG_TRIGGERS["self_made"]
        if (continuous_sales_days >= sm["min_continuous_sales_days"]
                and rebranding_done):
            suggestions.append(sm["tag"])
        return suggestions

    # ---------------- PENALTY SLA (§6) ----------------------------------- #
    @staticmethod
    def penalty_ship_check(order_age_business_days: float,
                           is_shipped: bool) -> RuleResult:
        if is_shipped:
            return RuleResult("penalty.ship_delay", False, "already shipped")
        sla = PENALTY_SLA
        if order_age_business_days >= sla["ship_delay_business_days_max"]:
            return RuleResult(
                "penalty.ship_delay.act", True,
                f"day {order_age_business_days:.1f} ≥ {sla['ship_delay_business_days_max']} → "
                f"execute: 대체상품 / 가송장 / personal contact",
                {"severity": "CRITICAL"},
            )
        if order_age_business_days >= sla["ship_delay_warning_at_business_days"]:
            return RuleResult(
                "penalty.ship_delay.check", True,
                f"day {order_age_business_days:.1f} approaching SLA",
                {"severity": "WARN"},
            )
        return RuleResult("penalty.ship_delay", False, "within SLA")

    @staticmethod
    def penalty_cs_check(age_hours: float, is_platform_talk: bool) -> RuleResult:
        sla = PENALTY_SLA
        if is_platform_talk:
            if age_hours >= sla["cs_platform_talk_max_hours"]:
                return RuleResult(
                    "penalty.cs_delay.platform_talk", True,
                    f"셀러톡 age {age_hours:.1f}h exceeded 24h",
                    {"severity": "CRITICAL"},
                )
            if age_hours >= sla["cs_platform_talk_urgent_at_hours"]:
                return RuleResult(
                    "penalty.cs_delay.platform_talk", True,
                    f"셀러톡 age {age_hours:.1f}h → URGENT (same-day required)",
                    {"severity": "URGENT"},
                )
        else:
            if age_hours >= sla["cs_inapp_hours_max"]:
                return RuleResult(
                    "penalty.cs_delay.in_app", True,
                    f"In-app age {age_hours:.1f}h exceeded 24h",
                    {"severity": "CRITICAL"},
                )
            if age_hours >= sla["cs_inapp_warning_at_hours"]:
                return RuleResult(
                    "penalty.cs_delay.in_app", True,
                    f"In-app age {age_hours:.1f}h approaching 24h",
                    {"severity": "WARN"},
                )
        return RuleResult("penalty.cs_delay", False, "within SLA")


# ---------------------------------------------------------------------------
# Singleton accessor
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_rules() -> RuleEngine:
    """Rule engine-ийн singleton."""
    return RuleEngine()
