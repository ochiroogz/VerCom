"""daily_morning_brief.py — Өдөр бүрийн 08:00 WTS entry-point.

Windows Task Scheduler-ээс:
    cd /d C:\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.daily_morning_brief

Үйл:
    MorningBrief agent-ийг run хийж, HTML email-ээ илгээнэ.
    Хэрэв activity байхгүй бол email илгээхгүй, зөвхөн log үлдээнэ.
"""
from __future__ import annotations

import sys

from loguru import logger

from src.agents.morning_brief import MorningBrief
from src.db import get_db
from src.utils.logging import configure_logging


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("DAILY MORNING BRIEF — start")
    logger.info("=" * 60)

    try:
        db = get_db()
        db.ensure_schema()
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB холболт эсвэл schema алдаа: {}", exc)
        return 2

    try:
        agent = MorningBrief(db=db)
        report = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("MorningBrief крах: {}", exc)
        db.log("CRITICAL", f"daily_morning_brief crashed: {exc}",
               source="daily_morning_brief")
        return 2

    logger.success(
        "MorningBrief дууслаа — {}",
        report.summary_line(),
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
