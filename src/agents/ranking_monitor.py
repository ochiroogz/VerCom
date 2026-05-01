"""ranking_monitor.py — RankingMonitor Agent.

Өдөр бүр ажиллах багц:

1. Үндсэн ажил нь TrendHunter-ийн хийсэн `RankingSnapshots`-ыг шинжлэх.
2. Бараа бүрийн 24 цагийн дотох "velocity" (rank өөрчлөлт)-ыг тооцоолж:
   * **Rising stars** — 24 цагт +20 эсвэл түүнээс илүү дээшилсэн SKU-уудыг
     тэмдэглэж `Status='Rising'` болгож шинэчилнэ.
   * **Sinking** — 24 цагт -30 эсвэл доош унасан, status өндөр зэрэгтэй
     SKU-уудыг `Status='Sinking'` болгоно.
   * **Hero detection** — 7 хоногийн дунд rank ≤ 30 байсан SKU-ийг
     `Status='Hero'` болгож тэмдэглэнэ.
3. Хариу үр дүнг summary report болгож email-ээр илгээх (хэрэв идэвхтэй
   байвал).

CLI:
    python -m src.agents.ranking_monitor
    python -m src.agents.ranking_monitor --window-hours 24 --no-email
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import get_db
from src.tools.integrations import send_email
from src.utils.logging import configure_logging

load_dotenv()

SOURCE_NAME = "RankingMonitor"
PLATFORM = "ably"

RISING_THRESHOLD = 20   # 24 цагт +20 ба түүнээс илүү
SINKING_THRESHOLD = -30  # 24 цагт -30 ба түүнээс бага
HERO_TOP_RANK = 30
HERO_DAYS = 7


@dataclass(slots=True)
class RankingMoveAlert:
    product_url: str
    product_name: Optional[str]
    delta: int
    from_rank: int
    to_rank: int
    category: Optional[str] = None

    def __str__(self) -> str:
        arrow = "↑" if self.delta > 0 else "↓"
        return (
            f"{arrow} {self.delta:+d} | {self.from_rank}→{self.to_rank} | "
            f"{(self.product_name or '')[:40]} | {self.product_url}"
        )


@dataclass(slots=True)
class RankingMonitorResult:
    started_at: datetime
    finished_at: datetime
    rising: list[RankingMoveAlert] = field(default_factory=list)
    sinking: list[RankingMoveAlert] = field(default_factory=list)
    heroes_count: int = 0
    products_analyzed: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"RankingMonitor finished in {self.duration_s:.1f}s",
            f"  - Products analyzed:  {self.products_analyzed}",
            f"  - Rising stars (Δ≥{RISING_THRESHOLD}):    {len(self.rising)}",
            f"  - Sinking SKUs (Δ≤{SINKING_THRESHOLD}):   {len(self.sinking)}",
            f"  - Heroes (top {HERO_TOP_RANK} for {HERO_DAYS}d):       {self.heroes_count}",
        ]
        if self.rising:
            lines.append("\nTop 5 Rising:")
            lines.extend(f"  {a}" for a in self.rising[:5])
        if self.sinking:
            lines.append("\nTop 5 Sinking:")
            lines.extend(f"  {a}" for a in self.sinking[:5])
        if self.errors:
            lines.append(f"\nErrors ({len(self.errors)}):")
            lines.extend(f"  * {e}" for e in self.errors)
        return "\n".join(lines)


class RankingMonitor:
    """Snapshot-уудыг шинжлэх daily агент."""

    def __init__(
        self,
        *,
        window_hours: int = 24,
        notify: bool = True,
    ) -> None:
        self.window_hours = window_hours
        self.notify = notify
        self.db = get_db()

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    def run(self) -> RankingMonitorResult:
        result = RankingMonitorResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )

        try:
            self._analyze_velocity(result)
            self._tag_heroes(result)
        except Exception as exc:  # noqa: BLE001
            logger.exception("RankingMonitor алдаа: {}", exc)
            result.errors.append(str(exc))
        finally:
            result.finished_at = datetime.now(timezone.utc)

        summary = result.summary()
        logger.info(summary)
        self.db.log("INFO", summary, source=SOURCE_NAME)

        if self.notify and (result.rising or result.sinking or result.errors):
            send_email(
                subject=(
                    f"[VerCom] Daily ranking report — "
                    f"{len(result.rising)}↑ / {len(result.sinking)}↓ / "
                    f"{result.heroes_count} heroes"
                ),
                body=summary,
            )

        return result

    # ------------------------------------------------------------------ #
    # Velocity analysis
    # ------------------------------------------------------------------ #
    def _analyze_velocity(self, result: RankingMonitorResult) -> None:
        """`window_hours` дотор хамгийн анхны болон сүүлийн snapshot-ыг
        харьцуулна.
        """
        sql = f"""
        WITH Recent AS (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY ProductURL
                       ORDER BY SnapshotAt DESC
                   ) AS rn_desc,
                   ROW_NUMBER() OVER (
                       PARTITION BY ProductURL
                       ORDER BY SnapshotAt ASC
                   ) AS rn_asc
              FROM RankingSnapshots
             WHERE Platform = ?
               AND SnapshotAt >= DATEADD(hour, -?, SYSUTCDATETIME())
        )
        SELECT
            cur.ProductURL,
            cur.ProductName,
            cur.Category,
            first.Position AS FromRank,
            cur.Position   AS ToRank
          FROM Recent cur
          JOIN Recent first
            ON first.ProductURL = cur.ProductURL AND first.rn_asc = 1
         WHERE cur.rn_desc = 1
           AND first.SnapshotID <> cur.SnapshotID;
        """
        rows = self.db.fetch_all(sql, (PLATFORM, self.window_hours))
        result.products_analyzed = len(rows)
        logger.info(
            "Velocity analysis: {} products with ≥2 snapshots in last {}h",
            len(rows), self.window_hours,
        )

        for row in rows:
            from_rank = int(row.FromRank)
            to_rank = int(row.ToRank)
            delta = from_rank - to_rank  # эерэг бол up
            alert = RankingMoveAlert(
                product_url=row.ProductURL,
                product_name=row.ProductName,
                delta=delta,
                from_rank=from_rank,
                to_rank=to_rank,
                category=row.Category,
            )
            if delta >= RISING_THRESHOLD:
                result.rising.append(alert)
                self._update_status(row.ProductURL, "Rising")
            elif delta <= SINKING_THRESHOLD:
                result.sinking.append(alert)
                self._update_status(row.ProductURL, "Sinking")

        result.rising.sort(key=lambda a: -a.delta)
        result.sinking.sort(key=lambda a: a.delta)

    # ------------------------------------------------------------------ #
    # Hero tagging
    # ------------------------------------------------------------------ #
    def _tag_heroes(self, result: RankingMonitorResult) -> None:
        """`HERO_DAYS` хоногийн турш дунд rank ≤ HERO_TOP_RANK байсан SKU-уудыг
        Hero болгоно.
        """
        sql = """
            SELECT ProductURL, AVG(CAST(Position AS FLOAT)) AS AvgRank,
                   COUNT(*) AS SnapshotCount
              FROM RankingSnapshots
             WHERE Platform = ?
               AND SnapshotAt >= DATEADD(day, -?, SYSUTCDATETIME())
          GROUP BY ProductURL
            HAVING COUNT(*) >= ?
               AND AVG(CAST(Position AS FLOAT)) <= ?;
        """
        # Өдөрт ядаж 1 удаа scan = 7 хоногт >= 5 snapshot шаардана
        min_snapshots = max(5, HERO_DAYS - 2)
        rows = self.db.fetch_all(
            sql,
            (PLATFORM, HERO_DAYS, min_snapshots, HERO_TOP_RANK),
        )
        result.heroes_count = len(rows)
        for row in rows:
            self._update_status(row.ProductURL, "Hero")
            logger.success(
                "🦸 HERO: avg_rank={:.1f} ({} snapshots) {}",
                float(row.AvgRank), int(row.SnapshotCount), row.ProductURL,
            )

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _update_status(self, product_url: str, status: str) -> None:
        # 'Hero' нь хамгийн өндөр статус — overwrite хийхгүй downgrade хийхгүй.
        if status == "Hero":
            self.db.execute(
                """
                UPDATE Products
                   SET Status = 'Hero',
                       UpdatedAt = SYSUTCDATETIME()
                 WHERE SourceURL = ? AND Status <> 'Hero'
                """,
                (product_url,),
            )
        else:
            self.db.execute(
                """
                UPDATE Products
                   SET Status = ?,
                       UpdatedAt = SYSUTCDATETIME()
                 WHERE SourceURL = ? AND Status NOT IN ('Hero', 'Ignored')
                """,
                (status, product_url),
            )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    configure_logging()

    parser = argparse.ArgumentParser(description="RankingMonitor agent")
    parser.add_argument("--window-hours", type=int, default=24)
    parser.add_argument("--no-email", action="store_true")
    args = parser.parse_args()

    agent = RankingMonitor(
        window_hours=args.window_hours, notify=not args.no_email
    )
    out = agent.run()
    print("\n" + out.summary())
