"""hourly_trend_scan.py — Цаг тутмын entry-point.

**Windows Task Scheduler**-аас доорх командаар дуудагдана:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.hourly_trend_scan

Гарах exit-code:
    0  — амжилттай
    1  — зарим алдаа гарсан (хэсэгчилсэн)
    2  — критик алдаа (scan огт хийгдсэнгүй)
"""
from __future__ import annotations

import sys

from loguru import logger

from src.agents.trend_hunter import TrendHunter
from src.db import get_db
from src.utils.logging import configure_logging


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("HOURLY TREND SCAN — start")
    logger.info("=" * 60)

    # DB schema-г дуудах бүрд `IF NOT EXISTS` шалгана (idempotent)
    db = get_db()
    try:
        db.ensure_schema()
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB schema-ийг batalgaajuulahad алдаа: {}", exc)
        return 2

    agent = TrendHunter()
    try:
        result = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("TrendHunter run-д критик алдаа: {}", exc)
        db.log("CRITICAL", f"hourly_trend_scan crashed: {exc}",
               source="hourly_trend_scan")
        return 2

    if result.errors:
        logger.warning("Хэсэгчилсэн алдаатай дууслаа ({} error)", len(result.errors))
        return 1

    logger.success("HOURLY TREND SCAN — done in {:.1f}s", result.duration_s)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
