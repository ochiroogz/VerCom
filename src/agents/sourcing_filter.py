"""sourcing_filter.py — SourcingFilter Agent (Phase 1.5).

TrendHunter-ийн output "Spotted" бүтээгдэхүүнүүдийг **Course-аас гарсан
sourcing rule**-аар filter хийнэ:

- `sourcing.exclude.brand` — 브랜드 상품 REJECT
- `sourcing.exclude.detailed` — logo/lettering/printing REJECT
- `sourcing.exclude.sinsang_sale` — Sinsang "세일" 태그 REJECT (not applicable
  to Ably trend layer; reserved for future SourcingPro integration)

Бүх rule-ийг pass хийсэн бараа л `Status` = `Candidate` болно.
Rejected бүтээгдэхүүнд `Status` = `Rejected` + `RejectedReason` хадгална.

CLI:
    python -m src.agents.sourcing_filter
    python -m src.agents.sourcing_filter --dry-run

Integration:
    TrendHunter → (этэй chained trigger) → SourcingFilter
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from src.db import get_db
from src.knowledge import get_rules
from src.utils.logging import configure_logging

SOURCE_NAME = "SourcingFilter"


@dataclass(slots=True)
class FilterResult:
    started_at: datetime
    finished_at: datetime
    evaluated: int = 0
    passed: int = 0
    rejected: int = 0
    errors: list[str] = field(default_factory=list)
    rejection_breakdown: dict[str, int] = field(default_factory=dict)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"SourcingFilter finished in {self.duration_s:.1f}s",
            f"  - evaluated: {self.evaluated}",
            f"  - passed:    {self.passed}",
            f"  - rejected:  {self.rejected}",
        ]
        if self.rejection_breakdown:
            lines.append("  - breakdown:")
            for rule, cnt in sorted(self.rejection_breakdown.items(),
                                    key=lambda x: -x[1]):
                lines.append(f"      * {rule}: {cnt}")
        if self.errors:
            lines.append(f"  - errors: {len(self.errors)}")
        return "\n".join(lines)


class SourcingFilter:
    """Course-rule-based sourcing filter."""

    def __init__(self, *, dry_run: bool = False,
                 limit: Optional[int] = None) -> None:
        self.dry_run = dry_run
        self.limit = limit
        self.db = get_db()
        self.rules = get_rules()

    def run(self) -> FilterResult:
        result = FilterResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )

        try:
            spotted = self._fetch_spotted()
            logger.info("Fetched {} 'Spotted' products to filter.", len(spotted))
            for row in spotted[: self.limit] if self.limit else spotted:
                result.evaluated += 1
                decision = self._evaluate(row)
                if decision["passed"]:
                    result.passed += 1
                    self._mark_candidate(row)
                else:
                    result.rejected += 1
                    primary = decision["reasons"][0].split(":")[0]
                    result.rejection_breakdown[primary] = (
                        result.rejection_breakdown.get(primary, 0) + 1
                    )
                    self._mark_rejected(row, decision["reasons"])
        except Exception as exc:  # noqa: BLE001
            logger.exception("SourcingFilter run failed.")
            result.errors.append(str(exc))
        finally:
            result.finished_at = datetime.now(timezone.utc)

        logger.info(result.summary())
        self.db.log("INFO", result.summary(), source=SOURCE_NAME)
        return result

    def _fetch_spotted(self) -> list[dict]:
        """Products.Status = 'Spotted' бүгд."""
        sql = (
            "SELECT ProductID, ProductName, SourceURL, SourcePlatform, "
            "       Status, Description "
            "FROM Products WHERE Status = 'Spotted'"
        )
        return self.db.query_dict(sql)

    def _evaluate(self, row: dict) -> dict:
        name = row.get("ProductName") or ""
        desc = row.get("Description") or ""
        passed, reasons = self.rules.sourcing_pass(
            product_name=name,
            description=desc,
            brand=None,  # Phase 1.5-д brand column байхгүй бол None
            tags=None,
        )
        return {"passed": passed, "reasons": reasons}

    def _mark_candidate(self, row: dict) -> None:
        if self.dry_run:
            logger.info("DRY-RUN candidate: {}", row.get("ProductName"))
            return
        self.db.update_product_status(
            row["ProductID"], status="Candidate",
            reason="sourcing_filter passed all rules",
        )

    def _mark_rejected(self, row: dict, reasons: list[str]) -> None:
        if self.dry_run:
            logger.info("DRY-RUN reject: {} — {}", row.get("ProductName"), reasons)
            return
        joined = "; ".join(reasons)
        self.db.update_product_status(
            row["ProductID"], status="Rejected", reason=joined,
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    configure_logging()

    parser = argparse.ArgumentParser(description="SourcingFilter agent")
    parser.add_argument("--dry-run", action="store_true",
                        help="DB-руу бичихгүй, зөвхөн evaluate хийнэ")
    parser.add_argument("--limit", type=int, default=None,
                        help="Үнэлэх бүтээгдэхүүний тоог хязгаарлах")
    args = parser.parse_args()

    agent = SourcingFilter(dry_run=args.dry_run, limit=args.limit)
    out = agent.run()
    print("\n" + out.summary())
