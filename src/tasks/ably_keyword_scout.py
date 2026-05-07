"""ably_keyword_scout.py — Scheduled entry-point for AblyKeywordScout.

**Windows Task Scheduler**-аас доорх командаар дуудна:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.ably_keyword_scout

Production cadence: 4-6 цаг тутамд (default keyword тоо × ~4 мин/keyword).
Demo: гар аар agent-ийг шууд run хийнэ — `python -m src.agents.ably_keyword_scout`.

Exit codes:
    0 — амжилттай
    1 — хэсэгчилсэн алдаа (зарим keyword fail)
    2 — критик алдаа (огт scan хийгдсэнгүй)
"""
from __future__ import annotations

import os
import sys

from loguru import logger

from src.agents.ably_keyword_scout import AblyKeywordScout
from src.db import get_db
from src.utils.logging import configure_logging


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("ABLY KEYWORD SCOUT — start")
    logger.info("=" * 60)

    db = get_db()
    try:
        # Light DB ping (init нь тусдаа `python -m src.db.db_manager init`-аар)
        db.fetch_one("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB холболт амжилтгүй: {}", exc)
        return 2

    brand_code = os.getenv("DEFAULT_BRAND") or None
    agent = AblyKeywordScout(brand_code=brand_code)

    try:
        result = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("AblyKeywordScout критик алдаа: {}", exc)
        db.log("CRITICAL", f"ably_keyword_scout crashed: {exc}",
               source="ably_keyword_scout")
        return 2

    if result.errors:
        logger.warning("Хэсэгчилсэн алдаатай дууслаа ({} error)", len(result.errors))
        return 1

    logger.success(
        "ABLY KEYWORD SCOUT — done in {:.1f}s, saved {} rows",
        result.duration_s, result.total_saved,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
