"""Naver Shopping scraper for keyword-based product discovery.

The first production goal is intentionally narrow:
    keyword -> broad search candidates -> product detail text -> numeric signals.

Naver Shopping blocks raw HTTP aggressively, so this scraper is browser-first and
keeps a persistent Playwright profile. It avoids a single brittle selector map by
collecting product-like anchors/cards and then parsing visible text from list and
detail pages.
"""
from __future__ import annotations

import json
import os
import random
import re
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Optional
from urllib.parse import parse_qs, quote, unquote, urlparse

from dotenv import load_dotenv
from loguru import logger

from src.utils.stealth import (
    build_stealth_context_kwargs,
    chromium_launch_args,
    is_headless,
    random_human_delay_ms,
    use_patchright,
    user_data_dir,
)

load_dotenv()


_COUNT_RE = re.compile(r"(?P<num>\d+(?:,\d{3})*(?:\.\d+)?)\s*(?P<unit>만|천|개)?")
_PRODUCT_ID_PATTERNS = (
    re.compile(r"/products/(?P<id>\d+)"),
    re.compile(r"/catalog/(?P<id>\d+)"),
    re.compile(r"[?&](?:nvMid|productId|catalogId)=(?P<id>\d+)"),
)


@dataclass(slots=True)
class NaverProductCandidate:
    """One product candidate collected from Naver Shopping."""

    keyword: str
    search_rank: int
    url: str
    title: str = ""
    price: Optional[int] = None
    mall_name: Optional[str] = None
    image_url: Optional[str] = None
    delivery_text: Optional[str] = None
    naver_product_id: Optional[str] = None
    purchase_count: Optional[int] = None
    like_count: Optional[int] = None
    review_count: Optional[int] = None
    review_rating: Optional[float] = None
    raw_text: Optional[str] = None
    raw_data: dict[str, Any] = field(default_factory=dict)

    def with_detail_text(self, text: str) -> "NaverProductCandidate":
        """Return a copy with purchase/like/review signals parsed from text."""
        signals = parse_naver_detail_signals(text)
        return replace(
            self,
            purchase_count=signals.get("purchase_count", self.purchase_count),
            like_count=signals.get("like_count", self.like_count),
            review_count=signals.get("review_count", self.review_count),
            review_rating=signals.get("review_rating", self.review_rating),
            raw_text=text[:10_000],
        )

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _import_sync_playwright():
    if use_patchright():
        try:
            from patchright.sync_api import sync_playwright  # type: ignore
            return sync_playwright
        except ImportError:
            logger.warning("patchright unavailable; falling back to playwright.")
    from playwright.sync_api import sync_playwright  # type: ignore
    return sync_playwright


def parse_korean_count(value: str | None) -> Optional[int]:
    """Parse Korean compact counts such as '2,789', '1.2만', '8천', '30개'."""
    if not value:
        return None
    match = _COUNT_RE.search(value.replace(" ", ""))
    if not match:
        return None
    num = float(match.group("num").replace(",", ""))
    unit = match.group("unit")
    if unit == "만":
        num *= 10_000
    elif unit == "천":
        num *= 1_000
    return int(num)


def extract_naver_product_id(url: str) -> Optional[str]:
    for pattern in _PRODUCT_ID_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group("id")
    return None


def normalize_naver_product_url(url: str) -> str:
    """Resolve common Naver redirect wrappers and remove volatile fragments."""
    if not url:
        return url
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    for key in ("url", "r", "targetUrl"):
        if key in qs and qs[key]:
            nested = unquote(qs[key][0])
            if nested.startswith("http"):
                return normalize_naver_product_url(nested)
    clean = parsed._replace(fragment="")
    return clean.geturl()


def _is_productish_url(url: str) -> bool:
    if not url:
        return False
    lower = url.lower()
    if "shopping.naver.com" not in lower and "cr.shopping.naver.com" not in lower:
        return False
    markers = ("/products/", "/catalog/", "/market-products/", "nvmid=", "productid=", "catalogid=")
    return any(m in lower for m in markers)


def parse_naver_detail_signals(text: str | None) -> dict[str, Any]:
    """Extract best-effort numeric signals from Naver list/detail visible text."""
    if not text:
        return {}
    compact = re.sub(r"\s+", " ", text)
    out: dict[str, Any] = {}

    purchase_patterns = (
        r"([0-9,.]+\s*(?:만|천)?)(?:개)?\s*구매중",
        r"구매(?:건수|수)?\s*([0-9,.]+\s*(?:만|천)?)",
        r"([0-9,.]+\s*(?:만|천)?)\s*구매\s*(?:중|건|완료)",
        r"실시간\s*구매\s*([0-9,.]+\s*(?:만|천)?)",
    )
    for pattern in purchase_patterns:
        match = re.search(pattern, compact)
        if match:
            out["purchase_count"] = parse_korean_count(match.group(1))
            break

    like_patterns = (
        r"(?:찜|좋아요)\s*([0-9,.]+\s*(?:만|천)?)",
        r"([0-9,.]+\s*(?:만|천)?)\s*(?:명이\s*)?찜",
        r"찜하기\s*([0-9,.]+\s*(?:만|천)?)",
        r"([0-9,.]+)\s*명이\s*찜",
        r"([0-9,.]+)\s*명\s*찜",
    )
    for pattern in like_patterns:
        match = re.search(pattern, compact)
        if match:
            out["like_count"] = parse_korean_count(match.group(1))
            break

    review_patterns = (
        r"(?:리뷰|상품평|구매평)\s*([0-9,.]+\s*(?:만|천)?)",
        r"([0-9,.]+\s*(?:만|천)?)\s*(?:개)?\s*(?:리뷰|상품평|구매평)",
    )
    for pattern in review_patterns:
        match = re.search(pattern, compact)
        if match:
            out["review_count"] = parse_korean_count(match.group(1))
            break

    rating_match = re.search(r"(?:평점|별점)\s*([0-5](?:\.\d+)?)", compact)
    if rating_match:
        with suppress(ValueError):
            out["review_rating"] = float(rating_match.group(1))

    return out


class NaverShoppingScraper:
    """Browser scraper for Naver Shopping keyword discovery."""

    SEARCH_URL = "https://search.shopping.naver.com/search/all"

    def __init__(
        self,
        *,
        headless: Optional[bool] = None,
        include_ads: bool = False,
        min_delay_ms: int = 1200,
        max_delay_ms: int = 3200,
    ) -> None:
        self.headless = is_headless() if headless is None else headless
        self.include_ads = include_ads
        self.min_delay_ms = min_delay_ms
        self.max_delay_ms = max_delay_ms
        self._pw_ctx = None
        self._pw = None
        self._browser_context = None
        self._page = None

    def start(self) -> None:
        if self._page is not None:
            return

        sync_playwright = _import_sync_playwright()
        self._pw_ctx = sync_playwright()
        self._pw = self._pw_ctx.__enter__()

        kwargs = build_stealth_context_kwargs(
            mobile=False,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0.0.0 Safari/537.36"
            ),
        )
        profile_dir = os.getenv("NAVER_PLAYWRIGHT_USER_DATA_DIR") or user_data_dir()
        self._browser_context = self._pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=self.headless,
            args=chromium_launch_args(),
            **kwargs,
        )
        self._page = (
            self._browser_context.pages[0]
            if self._browser_context.pages
            else self._browser_context.new_page()
        )
        self._page.set_default_timeout(20_000)
        self._page.set_default_navigation_timeout(45_000)
        logger.info("Naver scraper started (headless={}, profile={})", self.headless, profile_dir)

    def close(self) -> None:
        with suppress(Exception):
            if self._browser_context is not None:
                self._browser_context.close()
        with suppress(Exception):
            if self._pw_ctx is not None:
                self._pw_ctx.__exit__(None, None, None)
        self._browser_context = None
        self._page = None
        self._pw_ctx = None
        self._pw = None
        logger.info("Naver scraper closed.")

    def __enter__(self) -> "NaverShoppingScraper":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def search_products(
        self,
        keyword: str,
        *,
        max_candidates: int = 1000,
        page_size: int = 80,
        max_pages: Optional[int] = None,
        scroll_passes: int = 8,
    ) -> list[NaverProductCandidate]:
        """Collect up to max_candidates product-like search results."""
        if self._page is None:
            self.start()
        assert self._page is not None

        seen: set[str] = set()
        candidates: list[NaverProductCandidate] = []
        pages = max_pages or max(1, (max_candidates + page_size - 1) // page_size)

        for page_index in range(1, pages + 1):
            url = (
                f"{self.SEARCH_URL}?query={quote(keyword)}"
                f"&pagingIndex={page_index}&pagingSize={page_size}"
            )
            logger.info("Naver search page {} -> {}", page_index, keyword)
            self._page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            self._wait_or_raise_if_blocked()
            self._human_scroll(passes=scroll_passes)

            page_items = self._extract_candidates_from_page(keyword)
            added = 0
            for item in page_items:
                key = item.naver_product_id or item.url
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(replace(item, search_rank=len(candidates) + 1))
                added += 1
                if len(candidates) >= max_candidates:
                    return candidates
            logger.info("Naver page {} yielded {} new candidates", page_index, added)
            if added == 0 and page_index > 1:
                break
            self._sleep()

        return candidates

    def enrich_detail(self, candidate: NaverProductCandidate) -> NaverProductCandidate:
        """Open product detail page and enrich purchase/like/review signals."""
        if self._page is None:
            self.start()
        assert self._page is not None

        logger.debug("Naver detail rank={} {}", candidate.search_rank, candidate.url)
        self._page.goto(candidate.url, wait_until="domcontentloaded", timeout=45_000)
        self._wait_or_raise_if_blocked()
        # 구매중 / 찜 block-ууд ихэнхдээ доор lazy-load — scroll илүү хийх
        self._human_scroll(passes=6)
        text = self._page.locator("body").inner_text(timeout=8_000)
        enriched = candidate.with_detail_text(text)
        self._sleep()
        return enriched

    def _extract_candidates_from_page(self, keyword: str) -> list[NaverProductCandidate]:
        page = self._page
        assert page is not None
        raw_items = page.evaluate(
            """
            () => {
              const anchors = Array.from(document.querySelectorAll('a[href]'));
              const out = [];
              const productish = (href) => {
                const h = String(href || '').toLowerCase();
                return (h.includes('shopping.naver.com') || h.includes('cr.shopping.naver.com')) &&
                  (h.includes('/products/') || h.includes('/catalog/') ||
                   h.includes('/market-products/') || h.includes('nvmid=') ||
                   h.includes('productid=') || h.includes('catalogid='));
              };
              for (const a of anchors) {
                const href = a.href || '';
                if (!productish(href)) continue;
                const card = a.closest('li, div[class*="product"], div[class*="Product"], div[class*="item"], div[class*="basicList"], div[class*="adProduct"]') || a.parentElement;
                const text = (card && card.innerText || a.innerText || '').trim();
                if (!text) continue;
                const isAd = /광고/.test(text);
                const img = card ? card.querySelector('img') : null;
                out.push({
                  href,
                  title: (a.innerText || '').trim(),
                  text,
                  isAd,
                  imageUrl: img ? (img.currentSrc || img.src || null) : null
                });
              }
              return out;
            }
            """
        )
        candidates: list[NaverProductCandidate] = []
        for raw in raw_items:
            text = raw.get("text") or ""
            if raw.get("isAd") and not self.include_ads:
                continue
            url = normalize_naver_product_url(raw.get("href") or "")
            if not _is_productish_url(url):
                continue
            title = (raw.get("title") or "").strip() or _guess_title_from_card(text)
            price = _guess_price_from_card(text)
            signals = parse_naver_detail_signals(text)
            candidates.append(
                NaverProductCandidate(
                    keyword=keyword,
                    search_rank=0,
                    url=url,
                    title=title[:700],
                    price=price,
                    image_url=raw.get("imageUrl"),
                    naver_product_id=extract_naver_product_id(url),
                    purchase_count=signals.get("purchase_count"),
                    like_count=signals.get("like_count"),
                    review_count=signals.get("review_count"),
                    review_rating=signals.get("review_rating"),
                    raw_text=text[:5000],
                    raw_data={"source": "search_dom", "is_ad": bool(raw.get("isAd"))},
                )
            )
        return candidates

    def _human_scroll(self, *, passes: int) -> None:
        page = self._page
        assert page is not None
        for _ in range(passes):
            page.evaluate("window.scrollBy(0, window.innerHeight * 1.2)")
            time.sleep(random_human_delay_ms(500, 1300) / 1000)

    def _sleep(self) -> None:
        time.sleep(random.randint(self.min_delay_ms, self.max_delay_ms) / 1000)

    def _wait_or_raise_if_blocked(self) -> None:
        page = self._page
        assert page is not None
        time.sleep(2)
        text = page.locator("body").inner_text(timeout=8_000)
        block_markers = (
            "쇼핑 서비스 접속이 일시적으로 제한",
            "비정상적인 접근",
            "보안 확인을 완료해 주세요",
            "실제 사용자임을 확인",
            "영수증의 가게 위치",
        )
        if any(marker in text for marker in block_markers):
            raise RuntimeError(
                "Naver Shopping access is blocked by a security check. "
                "Run headed with the persistent profile and clear the challenge manually."
            )


def _guess_title_from_card(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        if re.search(r"\d[\d,]*\s*원", line):
            continue
        if line in {"광고", "찜하기", "방문"}:
            continue
        if len(line) >= 4:
            return line
    return lines[0] if lines else ""


def _guess_price_from_card(text: str) -> Optional[int]:
    match = re.search(r"(\d{1,3}(?:,\d{3})+|\d{4,})\s*원", text)
    if not match:
        return None
    with suppress(ValueError):
        return int(match.group(1).replace(",", ""))
    return None


if __name__ == "__main__":  # pragma: no cover
    import argparse
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Naver Shopping scraper smoke test")
    parser.add_argument("keyword")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    with NaverShoppingScraper(headless=args.headless) as scraper:
        items = scraper.search_products(args.keyword, max_candidates=args.limit)
    print(json.dumps([p.as_dict() for p in items[:5]], ensure_ascii=False, indent=2))
