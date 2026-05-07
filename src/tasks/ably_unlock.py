"""Open Ably search in the persistent browser profile for manual Cloudflare unlock.

Ably wraps `m.a-bly.com/search` with a Cloudflare Turnstile challenge on first
visit. The persistent profile (`./browser_data`) caches the resulting cookies
so subsequent automated runs proceed without challenge.

Workflow:
    1) RDP-аар сервер дээрээ `python -m src.tasks.ably_unlock --keyword "원피스"` ажиллуулна
    2) Browser нээгдэхэд Cloudflare-ийн "I am human" товчийг дарж шалгуулна
    3) Хайлтын үр дүн (бараанууд) гарсны дараа console-д `Enter` дарна
    4) Cookie хадгалаад browser хаагдана
    5) Дараа нь `python -m src.agents.ably_keyword_scout` нь автоматаар ажиллана

Args:
    --keyword: Эхлээд нээх search keyword (default: "원피스")
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from urllib.parse import quote

from dotenv import load_dotenv
from loguru import logger

from src.utils.logging import configure_logging
from src.utils.stealth import (
    build_stealth_context_kwargs,
    chromium_channel,
    chromium_launch_args,
    user_data_dir,
)

load_dotenv()


SEARCH_URL = (
    "https://m.a-bly.com/search?screen_name=SEARCH_RESULT"
    "&keyword={keyword}&search_type=RECENT"
    "&min_price={min_price}&max_price={max_price}"
    "&sorting_type=POPULAR"
)


def _import_sync_playwright():
    use_patchright = os.getenv("USE_PATCHRIGHT", "true").lower() == "true"
    if use_patchright:
        try:
            from patchright.sync_api import sync_playwright  # type: ignore
            return sync_playwright
        except ImportError:
            pass
    from playwright.sync_api import sync_playwright  # type: ignore
    return sync_playwright


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()

    parser = argparse.ArgumentParser(
        description="Open Ably search for manual Cloudflare unlock",
    )
    parser.add_argument("--keyword", default="원피스",
                        help="Search keyword (default: 원피스)")
    parser.add_argument("--min-price", type=int, default=8_000)
    parser.add_argument("--max-price", type=int, default=108_000)
    args = parser.parse_args()

    url = SEARCH_URL.format(
        keyword=quote(args.keyword, safe=""),
        min_price=args.min_price,
        max_price=args.max_price,
    )
    profile_dir = user_data_dir()

    logger.info("Opening Ably search for manual unlock: {!r}", args.keyword)
    logger.info("URL: {}", url)
    logger.info("Profile: {}", profile_dir)
    logger.info("Browser нээгдэнэ — Cloudflare 'I am human' товчийг дарна уу.")

    sync_playwright = _import_sync_playwright()
    with sync_playwright() as pw:
        kwargs = build_stealth_context_kwargs(mobile=True)
        launch_kwargs: dict = {
            "user_data_dir": profile_dir,
            "headless": False,
            **kwargs,
        }
        args = chromium_launch_args()
        if args:
            launch_kwargs["args"] = args
        channel = chromium_channel()
        if channel:
            launch_kwargs["channel"] = channel
            logger.info("Using channel={!r} (real Chrome if installed)", channel)
        ctx = pw.chromium.launch_persistent_context(**launch_kwargs)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Initial goto-д алдаа: {}", exc)
        time.sleep(2)

        print("\n" + "=" * 60)
        print("Browser-т:")
        print("  1) Хэрэв Cloudflare challenge гарвал 'I am human' товчийг дар")
        print("  2) Хайлтын үр дүн (барааны зургууд) бүрэн ачаалагдтал хүлээ")
        print("  3) Хэдэн scroll хийж 1-2 нэмэлт page лазы load хийгээрэй")
        print("  4) Дуусаад энд буцаж 'Enter' дарна уу")
        print("=" * 60)
        input("\n>>> Дууссаны дараа Enter: ")

        # Verify by reloading and checking if products appear in DOM
        try:
            page.reload(wait_until="domcontentloaded", timeout=45_000)
            time.sleep(3)
            html = page.content()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Reload алдаа: {}", exc)
            html = ""
        finally:
            ctx.close()

        # Heuristic check
        challenged = any(
            kw in html for kw in (
                "challenges.cloudflare", "Just a moment",
                "Verify you are human", "cf-please-wait",
            )
        )
        has_products = any(kw in html for kw in (
            "/goods/", "GOODS_CARD", "product",
        ))
        if challenged and not has_products:
            logger.warning("Cloudflare challenge хэвээр байна. Дахин оролдоорой.")
            return 1
        if has_products:
            logger.success("Search үр дүн харагдаж байна — unlock OK.")
            return 0
        logger.warning("Үр дүн тодорхойгүй — дахин ажиллуулах эсвэл logs шалгаарай.")
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
