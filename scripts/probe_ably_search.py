"""probe_ably_search.py — Discover Ably search API URL pattern.

Open Ably search page, capture ALL response URLs, dump pattern + first few
response samples. One-off — used to calibrate `AblyScraper.scrape_search()`
parsing logic.

Usage:
    python -m scripts.probe_ably_search "원피스"
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from loguru import logger

from src.tools.platforms.ably_scraper import AblyScraper
from src.utils.logging import configure_logging
from src.utils.stealth import random_human_delay_ms


def main() -> int:
    configure_logging()
    keyword = sys.argv[1] if len(sys.argv) > 1 else "원피스"
    out_dir = Path("docs/dev-notes")
    out_dir.mkdir(parents=True, exist_ok=True)
    captured: list[dict] = []

    url = (
        "https://m.a-bly.com/search?screen_name=SEARCH_RESULT"
        f"&keyword={quote(keyword, safe='')}"
        "&search_type=RECENT&min_price=8000&max_price=108000&sorting_type=POPULAR"
    )

    with AblyScraper() as scraper:
        page = scraper._page
        assert page is not None

        def _on_response(resp):
            try:
                u = resp.url
                ct = ""
                try:
                    ct = resp.headers.get("content-type", "")
                except Exception:  # noqa: BLE001
                    pass
                # Skip media/css/js by extension to keep noise down
                low = u.lower().split("?", 1)[0]
                if low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif",
                                 ".svg", ".ico", ".css", ".woff", ".woff2",
                                 ".ttf", ".mp4", ".webm")):
                    return
                body_len = 0
                body_text = ""
                try:
                    body = resp.body()
                    body_len = len(body) if body else 0
                    if body and body_len < 500_000:
                        body_text = body.decode("utf-8", errors="replace")
                except Exception:  # noqa: BLE001
                    pass
                captured.append({
                    "url": u,
                    "status": resp.status,
                    "content_type": ct,
                    "body_len": body_len,
                    "body_sample": body_text[:600],
                    "body_full": body_text,
                })
            except Exception as exc:  # noqa: BLE001
                logger.debug("capture skipped: {}", exc)

        page.on("response", _on_response)
        logger.info("GOTO {}", url)
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        time.sleep(3)

        for i in range(8):
            page.evaluate("window.scrollBy(0, window.innerHeight * 1.6)")
            sleep_ms = random_human_delay_ms(900, 1800)
            time.sleep(sleep_ms / 1000)
            logger.info("scroll {}/8 — captured so far: {}", i + 1, len(captured))

        time.sleep(2)
        page.remove_listener("response", _on_response)

    # ---- Analyze ----
    api_only = [c for c in captured if "/api/" in c["url"]]
    logger.success("Total responses captured: {} (api: {})", len(captured), len(api_only))

    url_buckets = Counter()
    for c in api_only:
        # Split on '?' to bucket by path
        path = c["url"].split("?", 1)[0]
        url_buckets[path] += 1

    print("\n=== Top API URL paths ===")
    for path, n in url_buckets.most_common(30):
        print(f"  {n:3d}  {path}")

    # Find responses that look like product lists (contain "sno" or "item")
    promising = [
        c for c in api_only
        if c["body_full"] and any(
            kw in c["body_full"] for kw in ("GOODS_CARD", '"sno"', '"item_list"', '"items"', 'goods_no')
        )
    ]
    print(f"\n=== Promising payloads (contain product markers): {len(promising)} ===")
    for c in promising[:5]:
        print(f"  - {c['url'][:140]}  [{c['body_len']} bytes]")

    # Save full dump
    out_path = out_dir / f"ably-search-probe-{keyword}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump([{
            "url": c["url"],
            "status": c["status"],
            "content_type": c["content_type"],
            "body_len": c["body_len"],
            "body_sample": c["body_sample"],
        } for c in captured], f, ensure_ascii=False, indent=2)
    logger.success("Wrote summary -> {}", out_path)

    # Save full bodies of promising responses (separately, larger)
    if promising:
        full_path = out_dir / f"ably-search-probe-{keyword}-bodies.json"
        with open(full_path, "w", encoding="utf-8") as f:
            json.dump([{
                "url": c["url"],
                "body": c["body_full"],
            } for c in promising], f, ensure_ascii=False, indent=2)
        logger.success("Wrote promising bodies -> {}", full_path)

    return 0


if __name__ == "__main__":
    sys.exit(main())
