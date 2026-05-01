"""daily_ranking_snapshot.py — Өдөр бүрийн entry-point.

**Windows Task Scheduler**-аас өдөрт нэг л удаа (жишээ: 23:55) дуудна:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.daily_ranking_snapshot

Зорилго:
    1. Хэрэв сүүлийн 6 цагт TrendHunter ажиллаагүй бол шинэ scan дуудна.
    2. RankingMonitor агентыг ажиллуулж rising/sinking/hero status-уудыг
       шинэчилнэ.
    3. Daily summary report-ыг email-ээр илгээнэ.
"""
from __future__ import annotations

import sys

from loguru import logger

from src.agents.ranking_monitor import RankingMonitor
from src.agents.trend_hunter import TrendHunter
from src.db import get_db
from src.utils.logging import configure_logging


def _last_scan_too_old(db, *, max_hours: int = 6) -> bool:
    row = db.fetch_one(
        """
        SELECT TOP 1 SnapshotAt
          FROM RankingSnapshots
         WHERE Platform = 'ably'
         ORDER BY SnapshotAt DESC
        """
    )
    if not row:
        return True
    age_row = db.fetch_one(
        "SELECT DATEDIFF(hour, ?, SYSUTCDATETIME())", (row.SnapshotAt,)
    )
    age = int(age_row[0]) if age_row else 999
    logger.debug("Сүүлийн snapshot {} цагийн өмнө байна", age)
    return age >= max_hours


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("DAILY RANKING SNAPSHOT — start")
    logger.info("=" * 60)

    db = get_db()
    try:
        db.ensure_schema()
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB schema алдаа: {}", exc)
        return 2

    # 1) Хэрэв сүүлийн scan хэт хуучин бол одоо нэг scan хийе
    if _last_scan_too_old(db):
        logger.info("Сүүлийн trend scan хуучирсан тул нэг scan дуудаж байна.")
        try:
            TrendHunter().run()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Гэнэтийн TrendHunter run алдаа: {}", exc)
            db.log("ERROR", f"daily auto-scan crashed: {exc}",
                   source="daily_ranking_snapshot")

    # 2) RankingMonitor дуудах
    monitor = RankingMonitor()
    try:
        result = monitor.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("RankingMonitor крах: {}", exc)
        db.log("CRITICAL", f"daily_ranking_snapshot crashed: {exc}",
               source="daily_ranking_snapshot")
        return 2

    if result.errors:
        logger.warning("Хэсэгчилсэн алдаатай дууслаа ({} error)", len(result.errors))
        return 1

    logger.success("DAILY RANKING SNAPSHOT — done in {:.1f}s", result.duration_s)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
