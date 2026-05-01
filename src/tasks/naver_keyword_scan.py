"""Daily Naver keyword scan entry-point.

Windows Task Scheduler:
    cd /d D:\\VerticalCom\\VerCom
    .\\venv\\Scripts\\python.exe -m src.tasks.naver_keyword_scan

Reads keywords from:
    1. --keywords CLI option
    2. NAVER_KEYWORDS env var (comma-separated)
    3. NAVER_KEYWORDS_FILE env var (one keyword per line)
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from src.agents.naver_keyword_miner import NaverKeywordMiner, render_markdown
from src.db import get_db
from src.utils.logging import configure_logging

load_dotenv()


def _env_int(name: str, default: int | None) -> int | None:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return int(raw)


def _read_keywords(cli_keywords: str | None = None) -> list[str]:
    if cli_keywords:
        return _split_keywords(cli_keywords)

    env_keywords = os.getenv("NAVER_KEYWORDS", "").strip()
    if env_keywords:
        return _split_keywords(env_keywords)

    file_path = Path(os.getenv("NAVER_KEYWORDS_FILE", "./config/naver_keywords.txt"))
    if not file_path.exists():
        return []
    keywords: list[str] = []
    for line in file_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        keywords.append(stripped)
    return keywords


def _split_keywords(raw: str) -> list[str]:
    return [k.strip() for k in raw.split(",") if k.strip()]


def _safe_slug(keyword: str) -> str:
    slug = re.sub(r"\s+", "-", keyword.strip())
    slug = re.sub(r'[<>:"/\\|?*]+', "-", slug)
    return slug[:80] or "keyword"


def _naver_tables_exist(db) -> bool:
    try:
        rows = db.query_dict(
            """
            SELECT name
              FROM sys.tables
             WHERE name IN ('NaverKeywordRuns', 'NaverProductSignals')
            """
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cannot verify Naver DB tables; report-only mode: {}", exc)
        return False
    names = {r.get("name") for r in rows}
    return {"NaverKeywordRuns", "NaverProductSignals"}.issubset(names)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()

    parser = argparse.ArgumentParser(description="Run daily Naver keyword mining batch")
    parser.add_argument("--keywords", type=str, default=None,
                        help="Comma-separated keyword override")
    parser.add_argument("--candidate-limit", type=int,
                        default=_env_int("NAVER_CANDIDATE_LIMIT", 350))
    parser.add_argument("--top", type=int,
                        default=_env_int("NAVER_SELECTED_LIMIT", 100))
    parser.add_argument("--detail-limit", type=int,
                        default=_env_int("NAVER_DETAIL_LIMIT", None))
    parser.add_argument("--dry-run", action="store_true",
                        help="Do not persist DB rows")
    args = parser.parse_args()

    keywords = _read_keywords(args.keywords)
    if not keywords:
        logger.error("No Naver keywords configured. Set NAVER_KEYWORDS or NAVER_KEYWORDS_FILE.")
        return 2

    report_dir = Path(os.getenv("NAVER_REPORT_DIR", "./docs/dev-notes/naver"))
    report_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("NAVER KEYWORD SCAN — start ({} keyword(s))", len(keywords))
    logger.info("=" * 60)

    db = get_db()
    persist = not args.dry_run and _naver_tables_exist(db)
    if not persist:
        logger.warning(
            "Naver DB persistence disabled for this run "
            "(dry_run={} or tables missing). Reports will still be written.",
            args.dry_run,
        )

    miner = NaverKeywordMiner(db=db)
    failures = 0
    total_selected = 0
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    for keyword in keywords:
        logger.info("Naver keyword batch: {}", keyword)
        result = miner.run_keyword(
            keyword,
            candidate_limit=int(args.candidate_limit),
            top_n=int(args.top),
            detail_limit=args.detail_limit,
            persist=persist,
        )
        total_selected += len(result.selected)
        if result.errors:
            failures += 1

        report_path = report_dir / f"{stamp}-{_safe_slug(keyword)}.md"
        report_path.write_text(render_markdown(result), encoding="utf-8")
        logger.info("Naver report written: {}", report_path)

    summary = (
        f"Naver keyword batch done: keywords={len(keywords)} "
        f"selected={total_selected} failures={failures}"
    )
    logger.info(summary)
    try:
        db.log("INFO" if failures == 0 else "ERROR", summary, source="naver_keyword_scan")
    except Exception:  # noqa: BLE001
        logger.debug("DB summary log skipped")

    return 1 if failures else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
