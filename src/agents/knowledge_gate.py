"""knowledge_gate.py — KnowledgeGate / WeeklyWinner Ranker (Phase 2A.0).

Зорилго:
    `KeywordSearchResults`-ийн сүүлийн scan дээр `11-BUSINESS-RULES-DB.md`-ийн
    БҮХ knowledge rule-ыг (sourcing.* + pricing.*) дамжуулж, **PASS** хийсэн
    бараа л "WeeklyWinner candidate" гэж тэмдэглэнэ. Бүх PASS / REJECT row-ыг
    `WeeklyWinners` хүснэгтэд audit log болгож хадгална (rule calibration loop
    -ийн input).

Стратеги (D11 + D12, 2026-05-07):
    - Strict pass-all-rules gate. Single rule fail → REJECT (warn биш).
    - Долоо хоногт 1-5 winner үүсэх таамаглалтай (quality > quantity).
    - Source platform-аас агентын output independent — Sinsang биш ч
      ажиллаж чаддаг (manual sourcing review-ийн қандидат тоо хэлбэрээр).

Pipeline:
    1) `latest_keyword_top_n` — per-keyword top-N (default 20)
    2) `latest_winner_scout_ids` — idempotency skip
    3) `keyword_price_medians` — `pricing.market_deviation` context
    4) `latest_price_decisions_by_scout` — PriceAdvisor traceability (optional)
    5) Per row: бүх gate-ыг дарааллаар үнэлж PASS|REJECT verdict гаргана
    6) Batch insert WeeklyWinners

CLI:
    python -m src.agents.knowledge_gate --dry-run
    python -m src.agents.knowledge_gate --brand F_BRAND --top 20
    python -m src.agents.knowledge_gate --keyword-id 5 --dry-run
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import WeeklyWinnerInput, get_db
from src.knowledge import get_rules, load_brand
from src.knowledge.rules import (
    MARKET_DEVIATION_RATIO,
    SOURCING_COST_LIMIT,
    SOURCING_RETAIL_THRESHOLD,
)
from src.knowledge.seasonal import get_current_season
from src.utils.logging import configure_logging

load_dotenv()

SOURCE_NAME = "KnowledgeGate"
PLATFORM = "ably"

# PriceAdvisor-ийн defaults-тай ижил байх ёстой (cost proxy зөвүүхэн)
DEFAULT_COST_RATIO = 0.20
DEFAULT_TOP_N = 20

# `pricing.min_low_cost` rule fires → KnowledgeGate энийг REJECT гэж үзнэ
# (역마진 risk-тай, маржингүй).
PRICING_REJECT_RULES = {
    "pricing.min_low_cost",
    "pricing.stuck_at_2x",
}


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class GateRuleHit:
    """Нэг gate-ийн result (RuleResult-ийн JSON-friendly view)."""

    rule_id: str
    fired: bool                                # True бол rule activate (REJECT)
    reason: str
    data: dict = field(default_factory=dict)


@dataclass(slots=True)
class GateVerdict:
    """Нэг scout row-ийн нэгтгэсэн KnowledgeGate verdict."""

    scout_result_id: Optional[int]
    keyword_id: Optional[int]
    product_url: str
    product_name: Optional[str]
    retail: Optional[int]
    estimated_cost: Optional[int]
    estimated_margin_pct: Optional[float]
    keyword_median: Optional[int]
    season: Optional[str]
    decision: str                              # 'PASS' | 'REJECT'
    primary_failed_rule: Optional[str]
    failed: list[GateRuleHit] = field(default_factory=list)
    passed: list[GateRuleHit] = field(default_factory=list)


@dataclass(slots=True)
class KnowledgeGateResult:
    started_at: datetime
    finished_at: datetime
    evaluated: int = 0
    passed: int = 0
    rejected: int = 0
    saved: int = 0
    skipped_existing: int = 0
    skipped_invalid: int = 0
    rejection_breakdown: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    samples: list[GateVerdict] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"KnowledgeGate finished in {self.duration_s:.1f}s",
            f"  - evaluated:        {self.evaluated}",
            f"  - PASS:             {self.passed}",
            f"  - REJECT:           {self.rejected}",
            f"  - saved (rows):     {self.saved}",
            f"  - skipped_existing: {self.skipped_existing}",
            f"  - skipped_invalid:  {self.skipped_invalid}",
        ]
        if self.rejection_breakdown:
            lines.append("  - rejection breakdown:")
            for rule, cnt in sorted(self.rejection_breakdown.items(),
                                     key=lambda x: -x[1]):
                lines.append(f"      * {rule}: {cnt}")
        if self.errors:
            lines.append(f"  - errors: {len(self.errors)}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class KnowledgeGate:
    """Strict pass-all-rules gate for sourcing candidate selection.

    Args:
        brand_code: Brand-scoped run (default = `.env DEFAULT_BRAND`)
        keyword_id: Зөвхөн нэг keyword (optional)
        top_n: Per-keyword top-N (default = `.env KG_TOP_N` or `PRICE_ADVISOR_TOP_N`)
        cost_ratio: retail × ratio = cost (default = `.env PRICE_COST_RATIO`)
        season: Override (default = `seasonal.get_current_season()`)
        retail_threshold: `sourcing.cost_ratio` retail floor (default 70_000)
        cost_limit: `sourcing.cost_ratio` cost ceiling (default 30_000)
        market_deviation_ratio: `pricing.market_deviation` multiplier (default 1.5)
        dry_run: DB-руу бичихгүй
    """

    def __init__(
        self,
        *,
        brand_code: Optional[str] = None,
        keyword_id: Optional[int] = None,
        top_n: Optional[int] = None,
        cost_ratio: Optional[float] = None,
        season: Optional[str] = None,
        retail_threshold: Optional[int] = None,
        cost_limit: Optional[int] = None,
        market_deviation_ratio: Optional[float] = None,
        dry_run: bool = False,
    ) -> None:
        self.brand_code = brand_code or os.getenv("DEFAULT_BRAND") or None
        self.keyword_id = keyword_id
        self.top_n = top_n if top_n is not None else _env_int(
            "KG_TOP_N",
            _env_int("PRICE_ADVISOR_TOP_N", DEFAULT_TOP_N),
        )
        self.cost_ratio = cost_ratio if cost_ratio is not None else _env_float(
            "PRICE_COST_RATIO", DEFAULT_COST_RATIO
        )
        self.season = season or os.getenv("SEASON_OVERRIDE") or get_current_season()
        self.retail_threshold = retail_threshold if retail_threshold is not None else _env_int(
            "SOURCING_RETAIL_THRESHOLD", SOURCING_RETAIL_THRESHOLD
        )
        self.cost_limit = cost_limit if cost_limit is not None else _env_int(
            "SOURCING_COST_LIMIT", SOURCING_COST_LIMIT
        )
        self.market_deviation_ratio = (
            market_deviation_ratio if market_deviation_ratio is not None
            else _env_float("MARKET_DEVIATION_RATIO", MARKET_DEVIATION_RATIO)
        )
        self.dry_run = dry_run
        self.db = get_db()
        self.rules = get_rules()

        if not (0 < self.cost_ratio < 1):
            raise ValueError(
                f"PRICE_COST_RATIO must be in (0, 1) — got {self.cost_ratio}"
            )
        if self.market_deviation_ratio <= 1.0:
            raise ValueError(
                f"MARKET_DEVIATION_RATIO must be > 1.0 — got "
                f"{self.market_deviation_ratio}"
            )

        self._brand_id: Optional[int] = None
        if self.brand_code:
            try:
                self._brand_id = load_brand(self.brand_code).brand_id
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Brand {} loadхэд алдаа: {}", self.brand_code, exc
                )

    # ------------------------------------------------------------------ #
    # Public entry
    # ------------------------------------------------------------------ #
    def run(self) -> KnowledgeGateResult:
        result = KnowledgeGateResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )
        try:
            rows = self.db.latest_keyword_top_n(
                keyword_id=self.keyword_id,
                brand_id=self._brand_id,
                platform=PLATFORM,
                top_n=self.top_n,
            )
            logger.info(
                "Loaded {} rows from latest scan (brand={}, keyword_id={}, top_n={})",
                len(rows), self.brand_code, self.keyword_id, self.top_n,
            )
            if not rows:
                logger.warning("KnowledgeGate: latest_keyword_top_n empty.")
                result.finished_at = datetime.now(timezone.utc)
                return result

            scout_ids = [_as_int(r.get("ResultID")) for r in rows]
            scout_ids_clean = [i for i in scout_ids if i is not None]
            already = self.db.latest_winner_scout_ids(
                scout_ids_clean, source=SOURCE_NAME
            )
            if already:
                logger.info(
                    "Skipping {} row(s) already gated by {} (idempotency).",
                    len(already), SOURCE_NAME,
                )

            # Pre-aggregate: median price per keyword
            keyword_ids = sorted({_as_int(r.get("KeywordID")) for r in rows
                                  if _as_int(r.get("KeywordID")) is not None})
            medians = self.db.keyword_price_medians(
                keyword_ids, platform=PLATFORM
            ) if keyword_ids else {}
            logger.debug("keyword_price_medians: {} keywords", len(medians))

            # Optional join: PriceAdvisor decisions for traceability
            price_decisions = self.db.latest_price_decisions_by_scout(
                scout_ids_clean, source="PriceAdvisor"
            )
            logger.debug(
                "Joined {} PriceAdvisor decisions for traceability.",
                len(price_decisions),
            )

            verdicts: list[WeeklyWinnerInput] = []
            for row in rows:
                result.evaluated += 1
                rid = _as_int(row.get("ResultID"))
                if rid is not None and rid in already:
                    result.skipped_existing += 1
                    continue
                verdict = self._evaluate_row(row, medians, price_decisions)
                if verdict is None:
                    result.skipped_invalid += 1
                    continue

                if verdict.decision == "PASS":
                    result.passed += 1
                else:
                    result.rejected += 1
                    if verdict.primary_failed_rule:
                        result.rejection_breakdown[verdict.primary_failed_rule] = (
                            result.rejection_breakdown.get(
                                verdict.primary_failed_rule, 0
                            ) + 1
                        )

                verdicts.append(self._to_input(verdict))

                if len(result.samples) < 8:
                    result.samples.append(verdict)

            if not verdicts:
                logger.warning(
                    "KnowledgeGate: no rows to write (all skipped or "
                    "invalid)."
                )
            elif not self.dry_run:
                inserted = self.db.insert_weekly_winners_batch(verdicts)
                result.saved = inserted
            else:
                logger.info(
                    "[DRY-RUN] Would insert {} WeeklyWinners rows "
                    "(PASS={}, REJECT={}).",
                    len(verdicts), result.passed, result.rejected,
                )
                result.saved = 0
        except Exception as exc:  # noqa: BLE001
            logger.exception("KnowledgeGate run-д алдаа")
            result.errors.append(str(exc))
        finally:
            result.finished_at = datetime.now(timezone.utc)

        summary = result.summary()
        logger.info(summary)
        try:
            self.db.log("INFO", summary, source=SOURCE_NAME)
        except Exception:  # noqa: BLE001
            pass
        return result

    # ------------------------------------------------------------------ #
    # Row evaluation
    # ------------------------------------------------------------------ #
    def _evaluate_row(
        self,
        row: dict,
        medians: dict[int, int],
        price_decisions: dict[int, dict],
    ) -> Optional[GateVerdict]:
        retail = _as_int(row.get("Price"))
        if not retail or retail <= 0:
            return None

        product_name = row.get("ProductName") or ""
        product_url = row["ProductURL"]
        keyword_id = _as_int(row.get("KeywordID"))
        cost = int(round(retail * self.cost_ratio))
        margin_pct = round((retail - cost) / retail * 100.0, 2) if retail else None
        median = medians.get(keyword_id) if keyword_id is not None else None

        # ----------- Sourcing rules -----------
        sourcing_rules = [
            self.rules.matches_sourcing_brand(product_name),
            self.rules.matches_sourcing_detailed(product_name),
            self.rules.cost_ratio_gate(
                retail=retail, cost=cost,
                retail_threshold=self.retail_threshold,
                cost_limit=self.cost_limit,
            ),
            self.rules.season_gate(product_name, season=self.season),
        ]

        # ----------- Pricing rules -----------
        # market_deviation
        pricing_rules = [
            self.rules.market_deviation_gate(
                price=retail, keyword_median=median,
                ratio=self.market_deviation_ratio,
            ),
        ]

        # min_low_cost / stuck_at_2x — re-use suggest_price_step
        # (retail, cost, no velocity) → if rule_id маань REJECT-list-тэй
        # бол fail гэж тооцоолно. (Lift / Hold нь PASS-д харш биш)
        try:
            rule_out = self.rules.suggest_price_step(
                cost=float(cost), current_price=float(retail),
                daily_sales_7d_avg=0.0,
            )
            rid = rule_out.get("rule_id") or ""
            pricing_rules.append(GateRuleHit(
                rule_id=rid,
                fired=(rid in PRICING_REJECT_RULES),
                reason=str(rule_out.get("reason") or "")[:300],
                data={"severity": rule_out.get("severity"),
                      "current_multiplier": rule_out.get("current_multiplier")},
            ))
        except Exception as exc:  # noqa: BLE001
            logger.debug("suggest_price_step failed: {}", exc)

        # ----------- Aggregate verdict -----------
        # Convert RuleResult → GateRuleHit
        all_hits: list[GateRuleHit] = []
        for r in sourcing_rules:
            all_hits.append(_to_hit(r))
        for r in pricing_rules:
            if isinstance(r, GateRuleHit):
                all_hits.append(r)
            else:
                all_hits.append(_to_hit(r))

        failed = [h for h in all_hits if h.fired]
        passed = [h for h in all_hits if not h.fired]
        decision = "REJECT" if failed else "PASS"
        primary = failed[0].rule_id if failed else None

        return GateVerdict(
            scout_result_id=_as_int(row.get("ResultID")),
            keyword_id=keyword_id,
            product_url=product_url,
            product_name=product_name,
            retail=retail,
            estimated_cost=cost,
            estimated_margin_pct=margin_pct,
            keyword_median=median,
            season=self.season,
            decision=decision,
            primary_failed_rule=primary,
            failed=failed,
            passed=passed,
        )

    # ------------------------------------------------------------------ #
    # WeeklyWinnerInput builder
    # ------------------------------------------------------------------ #
    def _to_input(self, v: GateVerdict) -> WeeklyWinnerInput:
        scan_at = None  # Не critical — DB row нь ScanAt-аас тусдаа `ComputedAt`
        return WeeklyWinnerInput(
            product_url=v.product_url,
            gate_decision=v.decision,
            platform=PLATFORM,
            source=SOURCE_NAME,
            brand_id=self._brand_id,
            keyword_id=v.keyword_id,
            scout_result_id=v.scout_result_id,
            scan_at=scan_at,
            product_sno=None,                  # populated only if column exists in row
            product_name=v.product_name,
            market_sno=None,
            market_name=None,
            retail_price=v.retail,
            discount_rate=None,
            estimated_cost=v.estimated_cost,
            estimated_margin_pct=v.estimated_margin_pct,
            keyword_median_price=v.keyword_median,
            season=v.season,
            primary_failed_rule=v.primary_failed_rule,
            failed_rules=json.dumps(
                [_hit_to_dict(h) for h in v.failed],
                ensure_ascii=False, default=str,
            ),
            passed_rules=json.dumps(
                [h.rule_id for h in v.passed],
                ensure_ascii=False,
            ),
            raw_payload=json.dumps({
                "cost_ratio": self.cost_ratio,
                "season": v.season,
                "retail_threshold": self.retail_threshold,
                "cost_limit": self.cost_limit,
                "market_deviation_ratio": self.market_deviation_ratio,
            }, ensure_ascii=False),
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _to_hit(r) -> GateRuleHit:
    """`RuleResult` → `GateRuleHit` (JSON-friendly)."""
    return GateRuleHit(
        rule_id=getattr(r, "rule_id", "unknown"),
        fired=bool(getattr(r, "passed", False)),  # RuleResult.passed=True == "fired"
        reason=str(getattr(r, "reason", ""))[:300],
        data=dict(getattr(r, "data", None) or {}),
    )


def _hit_to_dict(h: GateRuleHit) -> dict:
    return {
        "rule_id": h.rule_id,
        "fired": h.fired,
        "reason": h.reason,
        "data": _shallow_serializable(h.data),
    }


def _shallow_serializable(d: dict) -> dict:
    out = {}
    for k, v in (d or {}).items():
        if v is None or isinstance(v, (str, int, float, bool)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def _env_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("Invalid {}={!r} — using default {}", key, raw, default)
        return default


def _env_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid {}={!r} — using default {}", key, raw, default)
        return default


def _as_int(value) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse
    import sys

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    configure_logging()

    parser = argparse.ArgumentParser(
        description="KnowledgeGate / WeeklyWinner Ranker (Phase 2A.0)"
    )
    parser.add_argument("--brand", type=str, default=None,
                        help="Brand code (default = .env DEFAULT_BRAND)")
    parser.add_argument("--keyword-id", type=int, default=None,
                        help="Зөвхөн энэ KeywordID-ийн scan-ыг үнэлэх")
    parser.add_argument("--top", type=int, default=None,
                        help="Override .env KG_TOP_N (per-keyword)")
    parser.add_argument("--cost-ratio", type=float, default=None,
                        help="Override .env PRICE_COST_RATIO")
    parser.add_argument("--season", type=str, default=None,
                        help="Force a specific season (e.g. Summer)")
    parser.add_argument("--dry-run", action="store_true",
                        help="DB-руу бичихгүй, log-д буцаана")
    args = parser.parse_args()

    agent = KnowledgeGate(
        brand_code=args.brand,
        keyword_id=args.keyword_id,
        top_n=args.top,
        cost_ratio=args.cost_ratio,
        season=args.season,
        dry_run=args.dry_run,
    )
    out = agent.run()
    print("\n" + out.summary())
    if out.samples:
        print(f"\nFirst {len(out.samples)} verdicts:")
        for v in out.samples:
            name = (v.product_name or "")[:48]
            margin = (f"{v.estimated_margin_pct:.1f}%"
                      if v.estimated_margin_pct is not None else "-")
            primary = v.primary_failed_rule or "-"
            print(
                f"  [{v.decision:<6}] kw={v.keyword_id} "
                f"retail={v.retail:,} cost={v.estimated_cost:,} "
                f"margin={margin} primary_fail={primary}  {name}"
            )
