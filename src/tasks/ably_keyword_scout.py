"""ably_keyword_scout.py — Scheduled entry-point for AblyKeywordScout.

**Windows Task Scheduler**-аас доорх командаар дуудна:

    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.ably_keyword_scout

Production cadence: 4 цаг тутамд (default keyword тоо × ~4 мин/keyword).
Cloudflare unlock workflow scheduler-д тохиромжтой:

  * **Pre-flight cooldown**: сүүлийн `ABLY_BLOCK_COOLDOWN_HOURS` цагт
    SystemLogs-д `cloudflare_blocked` CRITICAL entry байгаа бол run-ыг
    skip хийж exit 0 буцаана. Win TS бузлаж бөмбөрцөглөхөөс сэргийлнэ.
  * **Block detection**: scout result бүх keyword `fetched=0` буцаасан бол
    Cloudflare suspect — `mark_cloudflare_block` дуудаж SystemLog-д бичнэ.
  * **Manual unlock**: `python -m src.tasks.ably_unlock` — challenge-ийг
    гар аар шалгасны дараа cooldown automatic дуусна.

Demo: гар аар agent-ийг шууд run хийнэ — `python -m src.agents.ably_keyword_scout`.

Exit codes:
    0 — амжилттай (эсвэл cooldown skip)
    1 — хэсэгчилсэн алдаа (зарим keyword fail / cloudflare suspected)
    2 — критик алдаа (DB холбогдсонгүй / scout crash)
"""
from __future__ import annotations

import os
import sys

from loguru import logger

from src.agents.ably_keyword_scout import AblyKeywordScout
from src.db import get_db
from src.utils.logging import configure_logging
from src.utils.scout_health import (
    cooldown_active,
    cooldown_remaining_hours,
    looks_empty_scout,
    mark_cloudflare_block,
)


def main() -> int:
    configure_logging()
    logger.info("=" * 60)
    logger.info("ABLY KEYWORD SCOUT — start")
    logger.info("=" * 60)

    db = get_db()
    try:
        db.fetch_one("SELECT 1")
    except Exception as exc:  # noqa: BLE001
        logger.exception("DB холболт амжилтгүй: {}", exc)
        return 2

    # -------- Pre-flight cooldown ------------------------------------- #
    blocked_at = cooldown_active(db)
    if blocked_at is not None:
        remaining = cooldown_remaining_hours(blocked_at)
        logger.warning(
            "Cloudflare cooldown идэвхтэй (last block at {}, ~{:.1f}h remaining). "
            "Run skipped — manual unlock хэрэгтэй: "
            "python -m src.tasks.ably_unlock",
            blocked_at, remaining,
        )
        db.log(
            "INFO",
            f"ably_keyword_scout skipped (cooldown {remaining:.1f}h remaining)",
            source="ably_keyword_scout",
        )
        return 0

    # -------- Run scout ----------------------------------------------- #
    brand_code = os.getenv("DEFAULT_BRAND") or None

    # Persistent profile pre-warm: scout-ыг өөрөө scraper-ыг нээдэг тул
    # энэ task үед бид өөрсдийн нь scraper instance үүсгэж pre_warm
    # хийгээд agent-д inject хийе.
    from src.tools.platforms.ably_scraper import AblyScraper
    scraper = AblyScraper()
    try:
        scraper.start()
        if not scraper.pre_warm():
            logger.warning(
                "pre_warm Cloudflare детект хийсэн — scout-аар оролдсон "
                "хэвээр (cooldown post-run-аар идэвхжих магадлалтай)."
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("pre_warm exception (continuing): {}", exc)

    agent = AblyKeywordScout(brand_code=brand_code, scraper=scraper)

    try:
        result = agent.run()
    except Exception as exc:  # noqa: BLE001
        logger.exception("AblyKeywordScout критик алдаа: {}", exc)
        db.log("CRITICAL", f"ably_keyword_scout crashed: {exc}",
               source="ably_keyword_scout")
        return 2
    finally:
        # Agent-ийн `_owns_scraper=False` тул бид өөрсдөө хаах ёстой
        # (success / error аль ч тохиолдолд browser process сэгт байна).
        try:
            scraper.close()
        except Exception:  # noqa: BLE001
            pass

    # -------- Post-run health check ----------------------------------- #
    if result.per_keyword and looks_empty_scout(result.per_keyword):
        # Бүх keyword `fetched=0` — Cloudflare суспект.
        n = len(result.per_keyword)
        detail = (
            f"all {n} keyword(s) returned 0 items — Cloudflare suspected"
        )
        logger.error(
            "Empty scout detected ({}). Marking cloudflare cooldown.", detail,
        )
        mark_cloudflare_block(db, detail=detail)
        return 1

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
