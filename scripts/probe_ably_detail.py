"""probe_ably_detail.py — Ably detail page-аас бүх API response + HTML-г
capture хийж disk-д хадгалах diagnostic тул.

Зорилго:
    `fetch_detail` нь like (찜) болон 구매중 тоог авч чадаагүй учрыг
    илрүүлэх. Бид:
      1) Browser-аар детайл хуудсанд navigate хийнэ
      2) `/api/...`, `/items/`, `/goods/` бүх 200 OK response-ыг capture
      3) `wait_until=networkidle` + 8 сек buffer
      4) `page.content()` (rendered HTML)
      5) Бүгдийг `docs/dev-notes/ably-detail-{sno}-*.json|html` файлд бичнэ

Хэрэглээ:
    python -m scripts.probe_ably_detail https://m.a-bly.com/goods/47116780
    python -m scripts.probe_ably_detail https://m.a-bly.com/goods/47116780 --wait 12
    python -m scripts.probe_ably_detail https://m.a-bly.com/goods/47116780 --interactive-unlock
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from contextlib import suppress
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger

from src.tools.platforms.ably_scraper import AblyScraper
from src.utils.logging import configure_logging


def _extract_sno(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.rstrip("/")
    return path.rsplit("/", 1)[-1] or "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "url",
        nargs="?",
        default="https://m.a-bly.com/goods/47116780",
        help="Ably detail URL (default: жишээ URL)",
    )
    parser.add_argument(
        "--wait", type=float, default=8.0,
        help="domcontentloaded-ын дараа хүлээх секунд (default 8.0)",
    )
    parser.add_argument(
        "--warm-home", action="store_true",
        help="Эхлээд m.a-bly.com home-руу очиж session warm хийнэ",
    )
    parser.add_argument(
        "--interactive-unlock", action="store_true",
        help="Cloudflare unlock хүсэлт + Enter хүлээх",
    )
    args = parser.parse_args()

    configure_logging()
    sno = _extract_sno(args.url)
    out_dir = Path("docs/dev-notes")
    out_dir.mkdir(parents=True, exist_ok=True)

    captured: list[dict] = []

    def _on_response(resp):
        try:
            u = resp.url
            low = u.lower().split("?", 1)[0]
            if low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg",
                             ".ico", ".css", ".woff", ".woff2", ".ttf",
                             ".mp4", ".webm", ".js")):
                return
            if resp.status != 200:
                return
            if not any(seg in u for seg in ("/items/", "/goods/", "/api/", "/v1/", "/v2/", "/v3/")):
                return
            body = resp.body()
            if not body:
                return
            text = body.decode("utf-8", errors="replace")
            captured.append({
                "url": u,
                "status": resp.status,
                "len": len(text),
                "body": text,
            })
        except Exception as exc:  # noqa: BLE001
            logger.debug("capture skipped: {}", exc)

    with AblyScraper() as scraper:
        page = scraper._page
        assert page is not None
        page.on("response", _on_response)

        if args.warm_home or args.interactive_unlock:
            logger.info("warming home page…")
            with suppress(Exception):
                page.goto("https://m.a-bly.com/", wait_until="domcontentloaded", timeout=30_000)
            if args.interactive_unlock:
                msg = (
                    "\n" + "=" * 60 +
                    "\n CLOUDFLARE UNLOCK\n" +
                    "=" * 60 +
                    "\nIn the browser:\n"
                    "  1) Click 'I am human' if Cloudflare appears\n"
                    "  2) Wait until any product/page loads\n"
                    "  3) Return here, press Enter\n" +
                    "=" * 60 + "\n"
                )
                sys.stdout.write(msg)
                sys.stdout.flush()
                try:
                    input(">>> Press Enter: ")
                except EOFError:
                    logger.warning("EOF — interactive prompt skipped")

        logger.info("navigating to detail: {}", args.url)
        try:
            page.goto(args.url, wait_until="domcontentloaded", timeout=45_000)
        except Exception as exc:
            logger.error("goto failed: {}", exc)
            return 1

        # Long wait — let lazy SPA components hydrate
        logger.info("waiting {}s for dynamic counters to render…", args.wait)
        time.sleep(args.wait)

        # Try networkidle as well (max 5 sec extra)
        with suppress(Exception):
            page.wait_for_load_state("networkidle", timeout=5_000)

        try:
            html = page.content()
        except Exception as exc:
            logger.warning("page.content() failed: {}", exc)
            html = ""

        # Try to grab some likely DOM strings via JS — broad sweep
        dom_texts: dict[str, list[str]] = {}
        try:
            dom_texts = page.evaluate(
                """
                () => {
                  const out = {by_aria: [], near_heart: [], buying_now: [], all_text_blocks: []};
                  // 1) aria-labels containing 찜 or 구매중
                  document.querySelectorAll('[aria-label]').forEach(el => {
                    const a = el.getAttribute('aria-label') || '';
                    if (a.includes('찜') || a.includes('구매') || a.includes('like')) {
                      out.by_aria.push(a + ' ::: ' + (el.innerText||'').slice(0,80));
                    }
                  });
                  // 2) all elements whose text mentions 찜 or 구매중
                  const all = document.querySelectorAll('*');
                  for (const el of all) {
                    if (!el.children || el.children.length > 0) continue;
                    const t = (el.innerText || '').trim();
                    if (!t) continue;
                    if (/찜|좋아요|like/i.test(t)) {
                      out.near_heart.push(t.slice(0, 120) + ' [' + el.tagName + ']');
                    }
                    if (/구매중|지금.*명|now.*buy/i.test(t)) {
                      out.buying_now.push(t.slice(0, 120) + ' [' + el.tagName + ']');
                    }
                  }
                  // 3) Sample of any short text containing digits + 만/천 OR pure digits
                  const seen = new Set();
                  for (const el of all) {
                    if (!el.children || el.children.length > 0) continue;
                    const t = (el.innerText || '').trim();
                    if (!t || t.length > 30) continue;
                    if (/^\\d/.test(t) || /\\d+\\.?\\d*[만천억]/.test(t)) {
                      if (!seen.has(t)) {
                        seen.add(t);
                        out.all_text_blocks.push(t);
                      }
                    }
                  }
                  return out;
                }
                """
            )
        except Exception as exc:
            logger.warning("DOM sweep failed: {}", exc)

        with suppress(Exception):
            page.remove_listener("response", _on_response)

    # Persist
    out_responses = out_dir / f"ably-detail-responses-{sno}.json"
    out_html = out_dir / f"ably-detail-html-{sno}.html"
    out_dom = out_dir / f"ably-detail-dom-{sno}.json"

    summary = []
    for c in captured:
        summary.append({
            "url": c["url"],
            "len": c["len"],
            "has_like": '"like' in c["body"],
            "has_buy": "구매중" in c["body"] or "buying" in c["body"].lower(),
            "has_jjim": "찜" in c["body"],
        })

    with open(out_responses, "w", encoding="utf-8") as f:
        json.dump(captured, f, ensure_ascii=False, indent=2)
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    with open(out_dom, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "dom_texts": dom_texts}, f,
                  ensure_ascii=False, indent=2)

    logger.success(
        "Saved: {} responses ({}), html ({} chars), dom sweep ({})",
        len(captured), out_responses.name, len(html), out_dom.name,
    )

    print("\n=== TOP 20 captured URLs ===")
    for s in summary[:20]:
        flags = []
        if s["has_jjim"]:
            flags.append("JJIM")
        if s["has_like"]:
            flags.append("like")
        if s["has_buy"]:
            flags.append("BUY")
        flag_str = " ".join(flags) or "-"
        print(f"  [{s['len']:>7}] {flag_str:<20} {s['url'][:120]}")

    print(f"\n=== DOM TEXT SAMPLES ===")
    for k, v in (dom_texts or {}).items():
        print(f"-- {k}: {len(v)} matches --")
        for line in v[:8]:
            try:
                print(f"   {line}")
            except UnicodeEncodeError:
                print(f"   {line.encode('ascii', 'replace').decode()}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
