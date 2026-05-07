"""verify_weekly_winners.py — Inspect WeeklyWinners infra after migration + run.

Sanity check for KnowledgeGate (Phase 2A.0) deployment:
  * WeeklyWinners table + 4 indexes + 2 views exist
  * Recent gate row counts (PASS / REJECT)
  * Sample PASS rows (potential winners)
  * Pending manual verification queue (vw_PendingWeeklyWinners)

Usage:
    .\\venv\\Scripts\\python.exe -m scripts.verify_weekly_winners
"""
from __future__ import annotations

import sys

from src.db import get_db


def _section(title: str) -> None:
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

    db = get_db()

    _section("1. Schema objects")
    rows = db.fetch_all("""
        SELECT name, type_desc
          FROM sys.objects
         WHERE name IN ('WeeklyWinners',
                        'vw_LatestWeeklyWinners',
                        'vw_PendingWeeklyWinners')
    """)
    for r in rows:
        print(f"  {r[0]:<32} ({r[1]})")
    if len(rows) < 3:
        print("  ⚠️  Missing one or more objects — apply migration first.")
        return 1

    _section("2. Indexes on WeeklyWinners")
    rows = db.fetch_all("""
        SELECT name, is_unique
          FROM sys.indexes
         WHERE object_id = OBJECT_ID('dbo.WeeklyWinners')
           AND (name LIKE 'IX_WW_%' OR name LIKE 'UQ_WW_%')
    """)
    for r in rows:
        unique = "UNIQUE" if r[1] else ""
        print(f"  {r[0]:<32} {unique}")

    _section("3. Row counts")
    row = db.fetch_one("SELECT COUNT(*) FROM WeeklyWinners")
    print(f"  WeeklyWinners total: {row[0]}")
    rows = db.fetch_all("""
        SELECT GateDecision, COUNT(*)
          FROM WeeklyWinners
         GROUP BY GateDecision
         ORDER BY GateDecision
    """)
    for r in rows:
        print(f"  {r[0]:<8}: {r[1]}")

    _section("4. Rejection breakdown")
    rows = db.fetch_all("""
        SELECT TOP (20) PrimaryFailedRule, COUNT(*) AS cnt
          FROM WeeklyWinners
         WHERE GateDecision = 'REJECT'
         GROUP BY PrimaryFailedRule
         ORDER BY cnt DESC
    """)
    if not rows:
        print("  (no REJECT rows yet)")
    for r in rows:
        print(f"  {r[0]:<32} {r[1]}")

    _section("5. Latest 10 PASS rows (winner candidates)")
    rows = db.fetch_all("""
        SELECT TOP (10)
               WinnerID, BrandID, KeywordID,
               RetailPrice, EstimatedCost, EstimatedMarginPct,
               KeywordMedianPrice, Season, ProductName
          FROM WeeklyWinners
         WHERE GateDecision = 'PASS'
         ORDER BY ComputedAt DESC
    """)
    if not rows:
        print("  (no PASS rows yet — run KnowledgeGate)")
    for r in rows:
        name = (r[8] or "")[:50]
        margin = f"{float(r[5]):.1f}%" if r[5] is not None else "-"
        median = f"{int(r[6]):,}" if r[6] is not None else "-"
        retail = f"{int(r[3]):,}" if r[3] is not None else "-"
        cost = f"{int(r[4]):,}" if r[4] is not None else "-"
        print(
            f"  #{r[0]:>4} brand={r[1]} kw={r[2]} retail={retail} "
            f"cost={cost} margin={margin} median={median} "
            f"season={r[7]}  {name}"
        )

    _section("6. Pending manual review (vw_PendingWeeklyWinners)")
    try:
        rows = db.fetch_all("""
            SELECT TOP (10) WinnerID, BrandCode, KeywordText,
                   RetailPrice, EstimatedMarginPct, ProductName
              FROM vw_PendingWeeklyWinners
        """)
        if not rows:
            print("  (no pending winners — all reviewed or none yet)")
        for r in rows:
            name = (r[5] or "")[:48]
            margin = f"{float(r[4]):.1f}%" if r[4] is not None else "-"
            print(
                f"  #{r[0]:>4} {r[1]} '{r[2]}' "
                f"retail={int(r[3]):,} margin={margin}  {name}"
            )
    except Exception as exc:
        print(f"  ⚠️  view query failed: {exc}")

    print()
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
