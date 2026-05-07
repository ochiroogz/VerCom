"""daily_price_advisor.py — Scheduled entry-point for PriceAdvisor (Path C).

**Windows Task Scheduler**-аас доорх командаар дуудна:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.daily_price_advisor

Production cadence: өдөрт нэг (08:15, AblyKeywordScout-ийн дараа). Сүүлийн
scan-аас top-N бүтээгдэхүүний pricing decision-уудыг ProductDecisions-д бичнэ.

Demo:
    python -m src.agents.price_advisor --dry-run

Exit codes:
    0 — амжилттай
    1 — хэсэгчилсэн алдаа (зарим row үнэлэгдсэнгүй ч batch insert OK)
    2 — критик алдаа (огт run хийгдсэнгүй / DB холбогдсонгүй)
"""
from __future__ import annotations

import os
import sys

from loguru import logger

from src.agents.price_advisor import PriceAdvisor
from src.db import get_db
from src.utils.logging import configure_logging


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("DAILY PRICE ADVISOR — start")
    logger.info("=" * 60)

    db = get_db()
    try:
        db.fetch_one("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB холболт амжилтгүй: {}", exc)
        return 2

    brand_code = os.getenv("DEFAULT_BRAND") or None
    try:
        agent = PriceAdvisor(brand_code=brand_code)
    except ValueError as exc:
        logger.error("PriceAdvisor конфигурац буруу: {}", exc)
        db.log("CRITICAL", f"daily_price_advisor config error: {exc}",
               source="daily_price_advisor")
        return 2

    try:
        result = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("PriceAdvisor критик алдаа: {}", exc)
        db.log("CRITICAL", f"daily_price_advisor crashed: {exc}",
               source="daily_price_advisor")
        return 2

    if result.errors:
        logger.warning("Хэсэгчилсэн алдаатай дууслаа ({} error)", len(result.errors))
        return 1

    logger.success(
        "DAILY PRICE ADVISOR — done in {:.1f}s, evaluated {} / saved {}",
        result.duration_s, result.evaluated, result.saved,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
