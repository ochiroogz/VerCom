"""Unit tests for src.knowledge.rules — Course-аас гарсан business rule engine."""
from __future__ import annotations

import pytest

from src.knowledge.rules import (
    LOW_COST_THRESHOLD,
    MIN_SELLING_PRICE_LOW_COST,
    RuleEngine,
    get_rules,
)


# ---------------------------------------------------------------------------
# Sourcing filter rules
# ---------------------------------------------------------------------------
class TestSourcing:
    def test_brand_detected_korean(self):
        r = RuleEngine.matches_sourcing_brand("폴로 클래식 셔츠")
        assert r.passed is True
        assert "폴로" in r.reason

    def test_brand_detected_english(self):
        r = RuleEngine.matches_sourcing_brand("Nike Air Max Sneaker")
        assert r.passed is True

    def test_plain_name_no_brand(self):
        r = RuleEngine.matches_sourcing_brand("무지 화이트 반팔티")
        assert r.passed is False

    def test_detailed_logo_detected(self):
        r = RuleEngine.matches_sourcing_detailed("큰 로고 티셔츠")
        assert r.passed is True

    def test_detailed_printing_detected(self):
        r = RuleEngine.matches_sourcing_detailed("그래픽 프린팅 후드")
        assert r.passed is True

    def test_plain_description_not_flagged(self):
        r = RuleEngine.matches_sourcing_detailed("베이직 반팔", "무지 단색")
        assert r.passed is False

    def test_sinsang_sale_tag_detected(self):
        r = RuleEngine.matches_sinsang_sale_tag(["세일", "여름"])
        assert r.passed is True

    def test_no_tags_safe(self):
        r = RuleEngine.matches_sinsang_sale_tag(None)
        assert r.passed is False

    def test_sourcing_pass_happy(self):
        passed, reasons = RuleEngine.sourcing_pass(
            product_name="무지 반팔티", description="면 100%", tags=["신상"]
        )
        assert passed is True
        assert reasons == []

    def test_sourcing_pass_reject_brand(self):
        passed, reasons = RuleEngine.sourcing_pass(
            product_name="어그 부츠", description="", tags=None,
        )
        assert passed is False
        assert any("brand" in r for r in reasons)

    def test_sourcing_pass_multi_rejection(self):
        passed, reasons = RuleEngine.sourcing_pass(
            product_name="폴로 로고 셔츠", description="", tags=["세일"],
        )
        assert passed is False
        assert len(reasons) >= 2


# ---------------------------------------------------------------------------
# Pricing progression
# ---------------------------------------------------------------------------
class TestPricing:
    def test_low_cost_below_minimum_warns(self):
        result = RuleEngine.suggest_price_step(
            cost=8_000, current_price=16_000, daily_sales_7d_avg=3,
        )
        assert result["rule_id"] == "pricing.min_low_cost"
        assert result["suggested_price"] == MIN_SELLING_PRICE_LOW_COST
        assert result["severity"] == "HIGH"

    def test_low_cost_meets_minimum(self):
        result = RuleEngine.suggest_price_step(
            cost=9_000, current_price=25_000, daily_sales_7d_avg=2,
        )
        assert result["rule_id"] != "pricing.min_low_cost"

    def test_stuck_at_2x_triggers_upsell(self):
        result = RuleEngine.suggest_price_step(
            cost=20_000, current_price=40_000, daily_sales_7d_avg=0,
        )
        assert result["rule_id"] == "pricing.stuck_at_2x"
        assert "upselling" in result["reason"].lower()

    def test_strong_sales_triggers_step_up(self):
        result = RuleEngine.suggest_price_step(
            cost=20_000, current_price=40_000, daily_sales_7d_avg=10,
        )
        assert result["suggested_multiplier"] is not None
        assert result["suggested_multiplier"] > 2.0

    def test_low_sales_holds(self):
        result = RuleEngine.suggest_price_step(
            cost=20_000, current_price=40_000, daily_sales_7d_avg=1,
        )
        assert result["rule_id"] == "pricing.hold"

    def test_hero_product_capped_at_4x(self):
        result = RuleEngine.suggest_price_step(
            cost=20_000, current_price=80_000, daily_sales_7d_avg=20,
        )
        # аль хэдийн 4x → дарагаах step байхгүй
        assert result["rule_id"] == "pricing.hold"


# ---------------------------------------------------------------------------
# Tag triggers
# ---------------------------------------------------------------------------
class TestTags:
    def test_all_three_tags_trigger(self):
        tags = RuleEngine.tag_suggestions(
            daily_sales=3, stock_days=5, reviews=10,
            continuous_sales_days=60, rebranding_done=True,
        )
        assert "[당일출고]" in tags
        assert "[주문폭주]" in tags
        assert "[자체제작]" in tags

    def test_no_tags_at_cold_start(self):
        tags = RuleEngine.tag_suggestions(
            daily_sales=0, stock_days=0, reviews=0,
            continuous_sales_days=0, rebranding_done=False,
        )
        assert tags == []

    def test_same_day_ship_requires_stock(self):
        tags = RuleEngine.tag_suggestions(
            daily_sales=5, stock_days=0, reviews=0,
            continuous_sales_days=0, rebranding_done=False,
        )
        assert "[당일출고]" not in tags

    def test_self_made_requires_rebranding(self):
        tags = RuleEngine.tag_suggestions(
            daily_sales=5, stock_days=5, reviews=10,
            continuous_sales_days=90, rebranding_done=False,
        )
        assert "[자체제작]" not in tags
        assert "[당일출고]" in tags
        assert "[주문폭주]" in tags


# ---------------------------------------------------------------------------
# Penalty SLA
# ---------------------------------------------------------------------------
class TestPenalty:
    def test_within_ship_sla(self):
        r = RuleEngine.penalty_ship_check(order_age_business_days=1.5, is_shipped=False)
        assert r.passed is False

    def test_already_shipped(self):
        r = RuleEngine.penalty_ship_check(order_age_business_days=4.0, is_shipped=True)
        assert r.passed is False
        assert "shipped" in r.reason

    def test_warning_zone(self):
        r = RuleEngine.penalty_ship_check(order_age_business_days=2.7, is_shipped=False)
        assert r.passed is True
        assert r.rule_id == "penalty.ship_delay.check"
        assert r.data["severity"] == "WARN"

    def test_critical_zone(self):
        r = RuleEngine.penalty_ship_check(order_age_business_days=3.5, is_shipped=False)
        assert r.passed is True
        assert r.rule_id == "penalty.ship_delay.act"
        assert r.data["severity"] == "CRITICAL"

    def test_platform_talk_urgent(self):
        r = RuleEngine.penalty_cs_check(age_hours=7.0, is_platform_talk=True)
        assert r.passed is True
        assert r.data["severity"] == "URGENT"

    def test_platform_talk_critical(self):
        r = RuleEngine.penalty_cs_check(age_hours=25.0, is_platform_talk=True)
        assert r.passed is True
        assert r.data["severity"] == "CRITICAL"

    def test_in_app_warn(self):
        r = RuleEngine.penalty_cs_check(age_hours=21.0, is_platform_talk=False)
        assert r.passed is True
        assert r.data["severity"] == "WARN"

    def test_in_app_fresh(self):
        r = RuleEngine.penalty_cs_check(age_hours=5.0, is_platform_talk=False)
        assert r.passed is False


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------
def test_get_rules_singleton():
    a = get_rules()
    b = get_rules()
    assert a is b
