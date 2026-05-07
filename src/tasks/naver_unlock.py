"""Open Naver Shopping in the persistent browser profile for manual security unlock.

Naver sometimes shows a "보안 확인" page before Shopping results. This helper
opens the same persistent profile used by the miner and waits while the operator
solves the challenge. After that, rerun `src.tasks.naver_keyword_scan`.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv
from loguru import logger

from src.tools.platforms.naver_scraper import NaverShoppingScraper
from src.utils.logging import configure_logging
from src.utils.stealth import build_stealth_context_kwargs, chromium_launch_args, user_data_dir

load_dotenv()


def _first_config_keyword() -> str:
    path = Path(os.getenv("NAVER_KEYWORDS_FILE", "./config/naver_keywords.txt"))
    if not path.exists():
        return "반팔티"
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped
    return "반팔티"


def _import_sync_playwright():
    from playwright.sync_api import sync_playwright
    return sync_playwright


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()

    parser = argparse.ArgumentParser(description="Open Naver Shopping for manual security unlock")
    parser.add_argument("--keyword", default=None,
                        help="Keyword to open. Defaults to first config keyword.")
    args = parser.parse_args()

    keyword = args.keyword or _first_config_keyword()
    url = f"{NaverShoppingScraper.SEARCH_URL}?query={quote(keyword)}&pagingIndex=1&pagingSize=80"
    profile_dir = os.getenv("NAVER_PLAYWRIGHT_USER_DATA_DIR") or user_data_dir()

    logger.info("Opening Naver Shopping for manual unlock: {}", keyword)
    logger.info("Persistent profile: {}", profile_dir)
    logger.info("Solve the security check in the browser, then return here and press Enter.")

    sync_playwright = _import_sync_playwright()
    with sync_playwright() as pw:
        kwargs = build_stealth_context_kwargs(
            mobile=False,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0.0.0 Safari/537.36"
            ),
        )
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False,
            args=chromium_launch_args(),
            **kwargs,
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        time.sleep(2)

        input("\nSolve Naver security check in the browser, then press Enter here...")

        try:
            page.reload(wait_until="domcontentloaded", timeout=45_000)
            time.sleep(2)
            text = page.locator("body").inner_text(timeout=8_000)
            if "보안 확인" in text or "실제 사용자임을 확인" in text:
                logger.warning("Security check still appears. Unlock not confirmed.")
                return 1
            logger.success("Naver page no longer looks like the security-check page.")
            return 0
        finally:
            ctx.close()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
