"""weekly_winner_ranker.py — Scheduled entry-point for KnowledgeGate (P2A.0).

**Windows Task Scheduler**-аас доорх командаар дуудна:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.weekly_winner_ranker

Production cadence: долоо хоногт нэг (Sun 09:00) — AblyKeywordScout-ийн
сүүлийн scan + PriceAdvisor-ийн ProductDecisions-аас context уншиж,
KnowledgeGate-аар strict pass-all-rules check хийж WeeklyWinners-д бичнэ.

**HOLD warning**: Server WTS-д бүртгэхгүй (D11 risk gate). Эхэндээ dev
laptop дээр manual run-аар burn-in хийж, M2.0 gate (≥1 manual-verified
profitable winner) хангагдсаны дараа WTS register лах.

Demo:
    python -m src.agents.knowledge_gate --dry-run
    python -m src.tasks.weekly_winner_ranker

Exit codes:
    0 — амжилттай (PASS байгаа эсэх ялгаагүй)
    1 — хэсэгчилсэн алдаа (зарим row үнэлэгдсэнгүй ч batch insert OK)
    2 — критик алдаа (огт run хийгдсэнгүй / DB холбогдсонгүй)
"""
from __future__ import annotations

import os
import sys

from loguru import logger

from src.agents.knowledge_gate import KnowledgeGate
from src.db import get_db
from src.utils.logging import configure_logging


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("WEEKLY WINNER RANKER — start")
    logger.info("=" * 60)

    db = get_db()
    try:
        db.fetch_one("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB холболт амжилтгүй: {}", exc)
        return 2

    brand_code = os.getenv("DEFAULT_BRAND") or None
    try:
        agent = KnowledgeGate(brand_code=brand_code)
    except ValueError as exc:
        logger.error("KnowledgeGate конфигурац буруу: {}", exc)
        db.log("CRITICAL", f"weekly_winner_ranker config error: {exc}",
               source="weekly_winner_ranker")
        return 2

    try:
        result = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("KnowledgeGate критик алдаа: {}", exc)
        db.log("CRITICAL", f"weekly_winner_ranker crashed: {exc}",
               source="weekly_winner_ranker")
        return 2

    if result.errors:
        logger.warning(
            "Хэсэгчилсэн алдаатай дууслаа ({} error)", len(result.errors)
        )
        return 1

    logger.success(
        "WEEKLY WINNER RANKER — done in {:.1f}s, evaluated {} → "
        "PASS={} REJECT={} (saved {})",
        result.duration_s,
        result.evaluated,
        result.passed,
        result.rejected,
        result.saved,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
