"""Quick verification helper: ensure ProductDecisions table + views exist.

Usage:
    python -m scripts.verify_price_decisions

Smoke-checks (read-only, vercom_app account is enough):
  * Tables: Keywords, KeywordSearchResults, ProductDecisions
  * Views:  vw_ProductTrend, vw_LatestProductDecisions
  * Counts in each table
  * Latest scan freshness (so we know the agent will have something to score)
  * Sample 3 rows from vw_LatestProductDecisions to confirm view shape
"""
from __future__ import annotations

import sys

from src.db import get_db


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

    db = get_db()

    rows = db.fetch_all(
        "SELECT name FROM sys.tables "
        "WHERE name IN ('ProductDecisions','KeywordSearchResults','Keywords') "
        "ORDER BY name"
    )
    print("Tables present:", [r.name for r in rows])

    rows = db.fetch_all(
        "SELECT name FROM sys.views "
        "WHERE name IN ('vw_ProductTrend','vw_LatestProductDecisions') "
        "ORDER BY name"
    )
    print("Views present:", [r.name for r in rows])

    cnt = db.fetch_one("SELECT COUNT(*) FROM KeywordSearchResults")
    print("KeywordSearchResults rows:", cnt[0] if cnt else 0)

    cnt = db.fetch_one("SELECT COUNT(*) FROM ProductDecisions")
    print("ProductDecisions rows:    ", cnt[0] if cnt else 0)

    latest = db.fetch_one(
        "SELECT TOP 1 ScanAt, KeywordID, "
        "       COUNT(*) OVER (PARTITION BY KeywordID, ScanAt) AS RowsInScan "
        "  FROM KeywordSearchResults ORDER BY ScanAt DESC"
    )
    if latest:
        print(f"Latest scan: KeywordID={latest[1]} at {latest[0]} ({latest[2]} rows)")
    else:
        print("Latest scan: <none>")

    print("\n--- vw_LatestProductDecisions sample (top 3 by ComputedAt) ---")
    sample = db.query_dict(
        "SELECT TOP 3 KeywordID, ProductSno, Decision, RetailPrice, "
        "       EstimatedCost, RecommendedPrice, MarginPct, RuleID, "
        "       Severity, ProductName "
        "  FROM vw_LatestProductDecisions "
        " ORDER BY ComputedAt DESC"
    )
    for r in sample:
        name = (r["ProductName"] or "")[:40]
        print(
            f"  kw={r['KeywordID']} sno={r['ProductSno']} "
            f"decision={r['Decision']:<12} retail={r['RetailPrice']} "
            f"cost={r['EstimatedCost']} rec={r['RecommendedPrice']} "
            f"margin={r['MarginPct']}% rule={r['RuleID']} "
            f"sev={r['Severity']}  {name}"
        )

    print("\n--- Decision breakdown (overall) ---")
    breakdown = db.query_dict(
        "SELECT Decision, COUNT(*) AS Cnt, AVG(MarginPct) AS AvgMargin "
        "  FROM ProductDecisions "
        " GROUP BY Decision ORDER BY Cnt DESC"
    )
    for r in breakdown:
        avg = f"{float(r['AvgMargin']):.1f}%" if r["AvgMargin"] is not None else "-"
        print(f"  {r['Decision']:<20} count={r['Cnt']:<4} avg_margin={avg}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
