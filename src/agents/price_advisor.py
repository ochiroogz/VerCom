"""price_advisor.py — PriceAdvisor Agent (Path C, Phase 1.5b lightweight).

Зорилго:
    `KeywordSearchResults`-ийн сүүлийн scan-аас per-keyword top-N мөрийг уншиж,
    `RuleEngine.suggest_price_step`-ийг (2.0x → 4.0x progression, min_low_cost,
    stuck_at_2x) ашиглан **RecommendedPrice + Margin%** тооцоолж
    `ProductDecisions` хүснэгтэд хадгална.

Sinsang интеграцигүй (Phase 3-д хийнэ) — өөрийн cost data байхгүй тул
"competitor retail × `PRICE_COST_RATIO`" гэсэн proxy ашиглана.
Velocity нь `vw_ProductTrend.SellGrowth / TrackedMinutes`-аар (Path B-аас
ирэх) бодит хувилбар-руу шилжих ёстой; одоохон sales байхгүй бол 0.

Pipeline:
    1) Latest scan per active keyword (brand-scoped эсвэл global)
    2) Per row:
        a) cost = retail × PRICE_COST_RATIO
        b) velocity_proxy = vw_ProductTrend.daily SellGrowth (fallback 0)
        c) RuleEngine.suggest_price_step → recommended price + rule_id
        d) Decision label-ийг rule_id → enum-руу map хийнэ
        e) Margin% = (recommended - cost) / recommended × 100
    3) Batch insert ProductDecisions

CLI:
    python -m src.agents.price_advisor --dry-run
    python -m src.agents.price_advisor --top 10
    python -m src.agents.price_advisor --keyword-id 5
    python -m src.agents.price_advisor --brand F_BRAND --top 5
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import ProductDecisionInput, get_db
from src.knowledge import get_rules, load_brand
from src.utils.logging import configure_logging

load_dotenv()

SOURCE_NAME = "PriceAdvisor"
PLATFORM = "ably"

# Default tunables (override via .env / CLI)
DEFAULT_COST_RATIO = 0.20
DEFAULT_TARGET_MARGIN_PCT = 50.0
DEFAULT_TOP_N = 20

# Rule ID → high-level Decision label
DECISION_MAP: dict[str, str] = {
    "pricing.min_low_cost":    "FloorPrice",
    "pricing.stuck_at_2x":     "InvestigateUpsell",
    "pricing.hold":            "Hold",
    # Step-up rule IDs are dynamically suffixed (`pricing.step.X_*`)
    # → handle prefix-аар "Lift"
}


# ---------------------------------------------------------------------------
# Result DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class PerDecisionLog:
    keyword_id: int
    product_sno: Optional[int]
    product_name: Optional[str]
    retail: Optional[int]
    estimated_cost: Optional[int]
    recommended: Optional[int]
    margin_pct: Optional[float]
    decision: str
    rule_id: str
    severity: Optional[str]


@dataclass(slots=True)
class PriceAdvisorResult:
    started_at: datetime
    finished_at: datetime
    evaluated: int = 0
    saved: int = 0
    decisions_breakdown: dict[str, int] = field(default_factory=dict)
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    samples: list[PerDecisionLog] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"PriceAdvisor finished in {self.duration_s:.1f}s",
            f"  - evaluated: {self.evaluated}",
            f"  - saved:     {self.saved}",
            f"  - skipped:   {self.skipped}",
        ]
        if self.decisions_breakdown:
            lines.append("  - by decision:")
            for d, cnt in sorted(self.decisions_breakdown.items(),
                                  key=lambda x: -x[1]):
                lines.append(f"      * {d}: {cnt}")
        if self.errors:
            lines.append(f"  - errors: {len(self.errors)}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class PriceAdvisor:
    """Lightweight pricing decision generator (no Sinsang).

    Args:
        brand_code: Brand-scoped run (optional). `None` бол DEFAULT_BRAND.
        keyword_id: Зөвхөн нэг keyword-ийн scan-ыг үнэлэх (optional).
        top_n:      Per-keyword top-N (default = `.env PRICE_ADVISOR_TOP_N`).
        cost_ratio: retail × ratio = cost (default = `.env PRICE_COST_RATIO`).
        target_margin_pct: Recommended price-ийн зорилтот margin% (default
                    = `.env PRICE_TARGET_MARGIN_PCT`). Зөвхөн raw_payload-д
                    хадгалагдана; цаашдын FloorPrice helper-т хэрэглэгдэнэ.
        dry_run:    DB-руу бичихгүй, log-д буцаана.
    """

    def __init__(
        self,
        *,
        brand_code: Optional[str] = None,
        keyword_id: Optional[int] = None,
        top_n: Optional[int] = None,
        cost_ratio: Optional[float] = None,
        target_margin_pct: Optional[float] = None,
        dry_run: bool = False,
    ) -> None:
        self.brand_code = brand_code or os.getenv("DEFAULT_BRAND") or None
        self.keyword_id = keyword_id
        self.top_n = top_n if top_n is not None else _env_int(
            "PRICE_ADVISOR_TOP_N", DEFAULT_TOP_N
        )
        self.cost_ratio = cost_ratio if cost_ratio is not None else _env_float(
            "PRICE_COST_RATIO", DEFAULT_COST_RATIO
        )
        self.target_margin_pct = target_margin_pct if target_margin_pct is not None else _env_float(
            "PRICE_TARGET_MARGIN_PCT", DEFAULT_TARGET_MARGIN_PCT
        )
        self.dry_run = dry_run
        self.db = get_db()
        self.rules = get_rules()

        if not (0 < self.cost_ratio < 1):
            raise ValueError(
                f"PRICE_COST_RATIO must be in (0, 1) — got {self.cost_ratio}"
            )
        if not (0 < self.target_margin_pct < 100):
            raise ValueError(
                f"PRICE_TARGET_MARGIN_PCT must be in (0, 100) — got "
                f"{self.target_margin_pct}"
            )

        self._brand_id: Optional[int] = None
        if self.brand_code:
            try:
                brand = load_brand(self.brand_code)
                self._brand_id = brand.brand_id
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Brand {} loadхэд алдаа: {}", self.brand_code, exc
                )

    # ------------------------------------------------------------------ #
    # Public entry
    # ------------------------------------------------------------------ #
    def run(self) -> PriceAdvisorResult:
        result = PriceAdvisorResult(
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

            # Idempotency: skip ScoutResultIDs that already have a decision
            # from this Source (UQ_PD_ScoutResult_Source would reject anyway,
            # but failing pre-flight is cleaner than reraising a constraint
            # violation in the middle of a batch).
            already_scored = self._already_scored_scout_ids(
                _as_int(row.get("ResultID")) for row in rows
            )
            if already_scored:
                logger.info(
                    "Skipping {} row(s) already scored by {} (idempotency).",
                    len(already_scored), SOURCE_NAME,
                )

            decisions: list[ProductDecisionInput] = []
            for row in rows:
                result.evaluated += 1
                rid = _as_int(row.get("ResultID"))
                if rid is not None and rid in already_scored:
                    result.skipped += 1
                    continue
                decision = self._evaluate_row(row)
                if decision is None:
                    result.skipped += 1
                    continue
                decisions.append(decision)
                result.decisions_breakdown[decision.decision] = (
                    result.decisions_breakdown.get(decision.decision, 0) + 1
                )
                if len(result.samples) < 5:
                    result.samples.append(PerDecisionLog(
                        keyword_id=decision.keyword_id or 0,
                        product_sno=decision.product_sno,
                        product_name=decision.product_name,
                        retail=decision.retail_price,
                        estimated_cost=decision.estimated_cost,
                        recommended=decision.recommended_price,
                        margin_pct=decision.margin_pct,
                        decision=decision.decision,
                        rule_id=decision.rule_id or "",
                        severity=decision.severity,
                    ))

            if not decisions:
                logger.warning(
                    "No decisions to write — latest_keyword_top_n returned 0 "
                    "evaluable rows."
                )
            elif not self.dry_run:
                inserted = self.db.insert_product_decisions_batch(decisions)
                result.saved = inserted
            else:
                logger.info(
                    "[DRY-RUN] Would insert {} ProductDecisions.", len(decisions)
                )
                result.saved = 0
        except Exception as exc:  # noqa: BLE001
            logger.exception("PriceAdvisor run-д алдаа")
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
    def _evaluate_row(self, row: dict) -> Optional[ProductDecisionInput]:
        """KeywordSearchResults row-аас ProductDecisionInput үүсгэх.

        Retail байхгүй (NULL/0) бол `Skip` гээд буцаахгүй (None буцна).
        """
        retail = _as_int(row.get("Price"))
        if not retail or retail <= 0:
            return None

        cost = int(round(retail * self.cost_ratio))
        # Velocity proxy: vw_ProductTrend-аас bring (fallback 0).
        product_sno = _as_int(row.get("ProductSno"))
        velocity_daily = 0.0
        if product_sno is not None:
            try:
                v = self.db.velocity_proxy_for(product_sno)
                if v is not None:
                    velocity_daily = float(v)
            except Exception:  # noqa: BLE001
                pass

        rule_out = self.rules.suggest_price_step(
            cost=float(cost),
            current_price=float(retail),
            daily_sales_7d_avg=velocity_daily,
            rank=_as_int(row.get("Rank")),
        )

        rule_id = rule_out.get("rule_id") or "pricing.unknown"
        decision_label = self._decision_label(rule_id)
        suggested_price = rule_out.get("suggested_price")
        recommended = (
            int(round(suggested_price)) if suggested_price is not None else None
        )
        margin_pct: Optional[float] = None
        if recommended is not None and recommended > 0:
            margin_pct = round((recommended - cost) / recommended * 100.0, 2)

        # Build raw payload (rule breakdown + tunables)
        payload = {
            "rule_engine_output": _serializable(rule_out),
            "cost_ratio_used": self.cost_ratio,
            "target_margin_pct_env": self.target_margin_pct,
            "velocity_proxy_daily": velocity_daily,
            "ksr_rank": _as_int(row.get("Rank")),
            "ksr_search_rank_original": _as_int(row.get("SearchRankOriginal")),
            "discount_rate": _as_int(row.get("DiscountRate")),
        }

        scan_at = row.get("ScanAt")
        if isinstance(scan_at, str):
            scan_at = None  # leave as None — driver will accept

        return ProductDecisionInput(
            product_url=row["ProductURL"],
            decision=decision_label,
            platform=PLATFORM,
            source=SOURCE_NAME,
            brand_id=_as_int(row.get("BrandID")) or self._brand_id,
            product_sno=product_sno,
            product_name=row.get("ProductName"),
            market_sno=_as_int(row.get("MarketSno")),
            market_name=row.get("MarketName"),
            keyword_id=_as_int(row.get("KeywordID")),
            scout_result_id=_as_int(row.get("ResultID")),
            scan_at=scan_at,
            retail_price=retail,
            discount_rate=_as_int(row.get("DiscountRate")),
            estimated_cost=cost,
            cost_ratio=round(self.cost_ratio, 4),
            recommended_price=recommended,
            target_margin_pct=round(self.target_margin_pct, 2),
            margin_pct=margin_pct,
            current_multiplier=_round(rule_out.get("current_multiplier"), 2),
            suggested_multiplier=_round(rule_out.get("suggested_multiplier"), 2),
            decision_reason=str(rule_out.get("reason") or "")[:500] or None,
            rule_id=rule_id[:80],
            severity=rule_out.get("severity"),
            velocity_proxy_daily=round(velocity_daily, 3),
            raw_payload=json.dumps(payload, ensure_ascii=False, default=str),
        )

    @staticmethod
    def _decision_label(rule_id: str) -> str:
        if rule_id in DECISION_MAP:
            return DECISION_MAP[rule_id]
        if rule_id.startswith("pricing.step."):
            return "Lift"
        return "Hold"

    def _already_scored_scout_ids(self, scout_ids) -> set[int]:
        """ProductDecisions-д аль хэдийн scored ScoutResultID set-ийг буцаана.

        Одоохон зөвхөн ижил Source (PriceAdvisor)-аар шалгана. Хэдхэн ID-г
        IN-clause-аар нэг round-trip-ээр шалгахын тулд chunk-аар хийнэ.
        """
        ids = sorted({i for i in scout_ids if i is not None})
        if not ids:
            return set()
        existing: set[int] = set()
        chunk_size = 500
        for i in range(0, len(ids), chunk_size):
            chunk = ids[i : i + chunk_size]
            placeholders = ",".join("?" for _ in chunk)
            sql = (
                f"SELECT ScoutResultID FROM ProductDecisions "
                f"WHERE Source = ? AND ScoutResultID IN ({placeholders})"
            )
            try:
                rows = self.db.fetch_all(sql, [SOURCE_NAME, *chunk])
                existing.update(int(r[0]) for r in rows if r[0] is not None)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Idempotency check failed: {}", exc)
                return set()
        return existing


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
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




def _round(value, ndigits: int) -> Optional[float]:
    if value is None:
        return None
    try:
        return round(float(value), ndigits)
    except (TypeError, ValueError):
        return None


def _serializable(d: dict) -> dict:
    """RuleEngine.suggest_price_step output-ийг JSON-safe болгох."""
    out = {}
    for k, v in d.items():
        if v is None or isinstance(v, (str, int, float, bool)):
            out[k] = v
        else:
            out[k] = str(v)
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse
    import sys

    # Windows cp949 console crashes on emoji / rare CJK in product names.
    # Force UTF-8 (with replacement) so the demo CLI never aborts mid-output.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    configure_logging()

    parser = argparse.ArgumentParser(description="PriceAdvisor agent (Path C)")
    parser.add_argument("--brand", type=str, default=None,
                        help="Brand code (default = .env DEFAULT_BRAND)")
    parser.add_argument("--keyword-id", type=int, default=None,
                        help="Зөвхөн энэ KeywordID-ийн сүүлийн scan-ыг үнэлэх")
    parser.add_argument("--top", type=int, default=None,
                        help="Override .env PRICE_ADVISOR_TOP_N (per-keyword)")
    parser.add_argument("--cost-ratio", type=float, default=None,
                        help="Override .env PRICE_COST_RATIO (e.g. 0.20)")
    parser.add_argument("--target-margin-pct", type=float, default=None,
                        help="Override .env PRICE_TARGET_MARGIN_PCT (e.g. 50)")
    parser.add_argument("--dry-run", action="store_true",
                        help="DB-руу бичихгүй, log-д буцаана")
    args = parser.parse_args()

    agent = PriceAdvisor(
        brand_code=args.brand,
        keyword_id=args.keyword_id,
        top_n=args.top,
        cost_ratio=args.cost_ratio,
        target_margin_pct=args.target_margin_pct,
        dry_run=args.dry_run,
    )
    out = agent.run()
    print("\n" + out.summary())
    if out.samples:
        print("\nFirst {} samples:".format(len(out.samples)))
        for s in out.samples:
            name = (s.product_name or "")[:50]
            margin = f"{s.margin_pct:.1f}%" if s.margin_pct is not None else "-"
            rec = f"{s.recommended:,}" if s.recommended is not None else "-"
            cost = f"{s.estimated_cost:,}" if s.estimated_cost is not None else "-"
            ret = f"{s.retail:,}" if s.retail is not None else "-"
            print(
                f"  [{s.decision:<18}] kw={s.keyword_id} sno={s.product_sno} "
                f"retail={ret} cost={cost} -> rec={rec} margin={margin} "
                f"({s.rule_id})  {name}"
            )
