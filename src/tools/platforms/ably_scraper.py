"""ably_scraper.py — Ably "Best" жагсаалтын барааг Playwright (+ patchright)
ашиглан татах модуль.

Энэхүү дахин refactor хийсэн хувилбар нь:

* Хуучин Gravity SDK-аас бүрэн салсан.
* `patchright`-ийн `sync_api`-ийг **анхдагч** ашигладаг (anti-bot).
* Хэрэв `patchright` суугаагүй бол `playwright`-руу автоматаар fallback хийнэ.
* Persistent profile (`./browser_data`) ашиглан Cloudflare-ийн challenge-уудыг
  цээрлэдэг.
* Хэрэглэгчтэй адил scroll, sleep, mouse pattern-уудтай.

Зорилго:
    1. `https://m.a-bly.com/category/best` руу очно.
    2. Best 100 барааг scroll lazy-load-аар ачаалах.
    3. Бараа бүрийн (URL, title, price, image, rank, seller) гаргаж авна.
    4. `AblyProduct` жагсаалт буцаана.

Хэрэглэх жишээ:
    from src.tools.platforms.ably_scraper import AblyScraper

    with AblyScraper() as scraper:
        products = scraper.scrape_best(limit=100)
        for p in products:
            print(p.rank, p.title, p.price)
"""
from __future__ import annotations

import json
import os
import re
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from typing import Any, Optional
from urllib.parse import quote

from dotenv import load_dotenv
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from src.utils.stealth import (
    build_stealth_context_kwargs,
    chromium_channel,
    chromium_launch_args,
    is_headless,
    random_human_delay_ms,
    use_patchright,
    user_data_dir,
)

load_dotenv()


# ---------------------------------------------------------------------------
# Domain object
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class AblyProduct:
    """Ably TODAY/RANKING feed-ийн нэг бараа.

    Шинэ API interception-based scraper-аас flow:
      sno           → unique product id (URL-т ашиглана)
      title         → product name
      price         → current price (KRW)
      original_price → pre-discount (discount_rate-ийг бодоход)
      discount_rate → %  (өгөгдөлтэй бол)
      sell_count    → sales counter (trending signal)
      market_name   → seller/brand shop name
      image_url     → cover image URL
      rank          → feed position (1..N as appeared in TODAY feed)
      category      → feed category label (e.g. "전체")
    """

    url: str
    title: str
    price: int
    image_url: Optional[str] = None
    rank: Optional[int] = None
    seller: Optional[str] = None
    category: Optional[str] = None

    sno: Optional[int] = None
    original_price: Optional[int] = None
    discount_rate: Optional[int] = None
    sell_count: Optional[int] = None
    market_name: Optional[str] = None
    market_sno: Optional[int] = None
    delivery_type: Optional[str] = None
    is_new: Optional[bool] = None

    # Detail-only enrichment (populated by fetch_detail)
    likes: Optional[int] = None
    buying_now: Optional[int] = None
    review_count: Optional[int] = None
    view_count: Optional[int] = None

    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AblyDetailMetrics:
    """Detail page-аас унших нэмэлт metric-үүд (fetch_detail-ийн return type)."""

    likes: Optional[int] = None          # 찜 (heart)
    buying_now: Optional[int] = None     # 구매중
    review_count: Optional[int] = None   # 리뷰
    view_count: Optional[int] = None     # Reserved (Ably-д ихэвчлэн алга)
    raw: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "title": self.title,
            "price": self.price,
            "image_url": self.image_url,
            "rank": self.rank,
            "seller": self.seller,
            "category": self.category,
            "sno": self.sno,
            "original_price": self.original_price,
            "discount_rate": self.discount_rate,
            "sell_count": self.sell_count,
            "market_name": self.market_name,
            "market_sno": self.market_sno,
            "delivery_type": self.delivery_type,
            "is_new": self.is_new,
        }


# ---------------------------------------------------------------------------
# Patchright / Playwright import shim
# ---------------------------------------------------------------------------
def _import_sync_playwright():
    """`patchright.sync_api` эсвэл `playwright.sync_api`-ийг буцаана."""
    if use_patchright():
        try:
            from patchright.sync_api import sync_playwright  # type: ignore
            logger.debug("patchright sync_api ашиглаж байна (stealth mode)")
            return sync_playwright
        except ImportError:
            logger.warning(
                "patchright олдсонгүй, playwright-руу fallback хийж байна. "
                "`pip install patchright && patchright install chromium` суулгаарай."
            )
    from playwright.sync_api import sync_playwright  # type: ignore
    return sync_playwright


# ---------------------------------------------------------------------------
# Ably scraper
# ---------------------------------------------------------------------------
class AblyScraper:
    """Ably TODAY/Best feed-ийг API interception замаар scrape хийнэ.

    Architecture (2026-05 re-write):
      1) Headed/headless browser-аар m.a-bly.com-д хандна
      2) `page.on('response')` listener регистерлэнэ
      3) `/api/v2/screens/TODAY/` (+ next_token pagination)-ийн JSON
         response-уудыг бүгдийг capture хийнэ
      4) Хүний шиг scroll-оор pagination trigger хийнэ
      5) `GOODS_CARD` item бүрийг парслаж `AblyProduct`-аар буцаана

    ⚠️ Ably-ийн "/category/best" public URL 2026 оноос 404 болсон.
    Тиймээс "Best 100" нэр нь "TODAY feed позиц" утгаар хадгалагдана —
    feed-д эртхэн харагдах бүтээгдэхүүн = илүү popular.
    """

    HOME_URL_DEFAULT = "https://m.a-bly.com/"
    API_SCREEN_PREFIX = "/api/v2/screens/"
    DEFAULT_SCREEN = "TODAY"

    def __init__(
        self,
        *,
        best_url: Optional[str] = None,
        ably_username: Optional[str] = None,
        ably_password: Optional[str] = None,
        headless: Optional[bool] = None,
    ) -> None:
        self.best_url = best_url or os.getenv("ABLY_BEST_URL", self.HOME_URL_DEFAULT)
        self.username = ably_username or os.getenv("ABLY_USERNAME") or None
        self.password = ably_password or os.getenv("ABLY_PASSWORD") or None
        self.headless = is_headless() if headless is None else headless
        self._captured_screens: list[dict[str, Any]] = []

        # Lazy-инициализаци (context manager-ээр)
        self._pw_ctx = None
        self._pw = None
        self._browser_context = None
        self._page = None

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        if self._page is not None:
            return

        sync_playwright = _import_sync_playwright()
        self._pw_ctx = sync_playwright()
        self._pw = self._pw_ctx.__enter__()

        kwargs = build_stealth_context_kwargs(mobile=True)
        launch_kwargs: dict[str, Any] = {
            "user_data_dir": user_data_dir(),
            "headless": self.headless,
            **kwargs,
        }
        # Patchright safety: launch args + channel
        args = chromium_launch_args()
        if args:
            launch_kwargs["args"] = args
        channel = chromium_channel()
        if channel:
            launch_kwargs["channel"] = channel
        # Persistent context — Cloudflare-д "анх удаа" биш гэж харагддаг
        self._browser_context = self._pw.chromium.launch_persistent_context(**launch_kwargs)
        self._page = (
            self._browser_context.pages[0]
            if self._browser_context.pages
            else self._browser_context.new_page()
        )
        # Default timeout-уудыг арай sapog
        self._page.set_default_timeout(20_000)
        self._page.set_default_navigation_timeout(40_000)
        logger.info(
            "Playwright эхэллээ (headless={}, profile={})",
            self.headless,
            user_data_dir(),
        )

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
        logger.info("Playwright хаагдлаа.")

    def __enter__(self) -> "AblyScraper":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------------ #
    # Scrape entry point (API interception)
    # ------------------------------------------------------------------ #
    @retry(
        retry=retry_if_exception_type((TimeoutError, RuntimeError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=20),
        reraise=True,
    )
    def scrape_best(
        self,
        *,
        limit: int = 100,
        scroll_passes: int = 10,
        category_label: Optional[str] = None,
    ) -> list[AblyProduct]:
        """TODAY feed-ээс AblyProduct жагсаалт буцаана.

        Args:
            limit: Хамгийн ихдээ татах бүтээгдэхүүний тоо.
            scroll_passes: Лазы ачаалалт хийх scroll-ийн тоо. Хэдэн ч тэм
                олон item хэрэгтэй бол илүү өндөр утга.
            category_label: (Deprecated тэмдэглэл) — Ably TODAY feed нь
                хэрэглэгчийн сонгосон категорид бус, доордоо бүх категорт
                хамааралтай item-уудыг буцаана. Одоогоор `category` field-д л
                хадгалагддаг.
        """
        if self._page is None:
            self.start()
        page = self._page
        assert page is not None

        self._captured_screens.clear()
        def _on_response(resp):
            try:
                if self.API_SCREEN_PREFIX not in resp.url:
                    return
                if resp.status != 200:
                    return
                body = resp.body()
                if not body:
                    return
                text = body.decode("utf-8", errors="replace")
                self._captured_screens.append({"url": resp.url, "body": text})
            except Exception as exc:  # noqa: BLE001
                logger.debug("response capture skipped: {}", exc)

        page.on("response", _on_response)
        try:
            logger.info("Ably home нээх -> {}", self.best_url)
            try:
                page.goto(self.best_url, wait_until="domcontentloaded", timeout=45_000)
            except Exception as exc:
                raise RuntimeError(f"Ably home нээгдсэнгүй: {exc}") from exc

            # Initial feed ачаалал хүртэл бага зэрэг хүлээнэ
            time.sleep(3)

            self._human_scroll(passes=scroll_passes)

            if not self._captured_screens:
                raise RuntimeError(
                    "Ably TODAY API response captured хийгдсэнгүй "
                    "(session/anti-bot issue магадлалтай)."
                )
        finally:
            # Remove response handler so it doesn't leak across scrapes
            try:
                page.remove_listener("response", _on_response)
            except Exception:  # noqa: BLE001
                pass

        products = self._parse_captured_screens(
            limit=limit, category_label=category_label
        )
        logger.info(
            "Ably scrape амжилттай: {} бараа (limit={}, captures={})",
            len(products), limit, len(self._captured_screens),
        )
        return products

    def _parse_captured_screens(
        self,
        *,
        limit: int,
        category_label: Optional[str],
    ) -> list[AblyProduct]:
        """Captured `/api/v2/screens/...` response JSON-оос AblyProduct-уудыг гарган авна."""
        seen_snos: set[int] = set()
        products: list[AblyProduct] = []
        rank = 0

        for cap in self._captured_screens:
            try:
                payload = json.loads(cap["body"])
            except json.JSONDecodeError:
                continue
            for comp in payload.get("components", []) or []:
                entity = comp.get("entity") or {}
                item_list = entity.get("item_list") or []
                if not isinstance(item_list, list):
                    continue
                for it in item_list:
                    if not isinstance(it, dict):
                        continue
                    if it.get("type") != "GOODS_CARD":
                        continue
                    item_entity = it.get("item_entity") or {}
                    item = item_entity.get("item")
                    if not isinstance(item, dict):
                        continue
                    sno = item.get("sno")
                    if not isinstance(sno, int) or sno in seen_snos:
                        continue
                    seen_snos.add(sno)
                    rank += 1
                    product = AblyProduct(
                        url=f"https://m.a-bly.com/goods/{sno}/",
                        title=item.get("name") or "",
                        price=int(item.get("price") or 0),
                        image_url=item.get("image"),
                        rank=rank,
                        seller=item.get("market_name"),
                        category=category_label,
                        sno=sno,
                        original_price=item.get("original_price"),
                        discount_rate=item.get("discount_rate"),
                        sell_count=item.get("sell_count"),
                        market_name=item.get("market_name"),
                        market_sno=item.get("market_sno"),
                        delivery_type=item.get("delivery_type"),
                        is_new=item.get("is_new"),
                        raw={"screen_url": cap["url"]},
                    )
                    products.append(product)
                    if len(products) >= limit:
                        return products
        return products

    # ------------------------------------------------------------------ #
    # Search by keyword (Phase 1 — AblyKeywordScout)
    # ------------------------------------------------------------------ #
    SEARCH_URL_TEMPLATE = (
        "https://m.a-bly.com/search?screen_name=SEARCH_RESULT"
        "&keyword={keyword}&search_type=RECENT"
        "&min_price={min_price}&max_price={max_price}"
        "&sorting_type={sorting}"
    )

    # Search API capture writes ALL JSON-ish responses here for diagnostic
    # dumping when no products are parsed.
    _captured_search_meta: list[dict[str, Any]] = []

    @retry(
        retry=retry_if_exception_type((TimeoutError, RuntimeError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=20),
        reraise=True,
    )
    def scrape_search(
        self,
        keyword: str,
        *,
        target: int = 300,
        min_price: int = 8_000,
        max_price: int = 108_000,
        sorting: str = "POPULAR",
        max_scroll_passes: int = 30,
        debug_dump: Optional[str] = None,
    ) -> list[AblyProduct]:
        """Keyword search-аар `target` хүртэл бараа татна (POPULAR sorted).

        URL pattern (server-side filter):
            m.a-bly.com/search?screen_name=SEARCH_RESULT
            &keyword={keyword}&search_type=RECENT
            &min_price={..}&max_price={..}&sorting_type=POPULAR

        Args:
            keyword: Хайлтын үг (Korean OK, automatic URL-encode).
            target:  Хамгийн ихдээ татах бүтээгдэхүүний тоо.
            min_price/max_price: Server-side үнийн хязгаар (KRW).
            sorting: POPULAR | RECENT | LOW_PRICE | HIGH_PRICE (Ably-ийн
                sorting_type параметр). Demo-д POPULAR.
            max_scroll_passes: Аюулгүйн дээд тоо — endless scroll-оос гарах
                цөмөвчилгөө. Шинэ item ачаалагдахаа болих хүртэл scroll-оо.

        Returns:
            list[AblyProduct] — search rank order-оор (POPULAR sorted).
        """
        if self._page is None:
            self.start()
        page = self._page
        assert page is not None

        url = self.SEARCH_URL_TEMPLATE.format(
            keyword=quote(keyword, safe=""),
            min_price=int(min_price),
            max_price=int(max_price),
            sorting=sorting,
        )
        logger.info("Ably search keyword={!r} target={} url={}", keyword, target, url)

        self._captured_screens.clear()
        self._captured_search_meta.clear()

        def _on_response(resp):
            try:
                u = resp.url
                # Skip media/css/font/js by extension
                low = u.lower().split("?", 1)[0]
                if low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif",
                                 ".svg", ".ico", ".css", ".woff", ".woff2",
                                 ".ttf", ".mp4", ".webm", ".js")):
                    return
                if resp.status != 200:
                    return
                # Only API-ish responses
                if "/api/" not in u and "/v1/" not in u and "/v2/" not in u:
                    return
                body = resp.body()
                if not body:
                    return
                text = body.decode("utf-8", errors="replace")
                # Dual track: full body if shape looks like product list,
                # otherwise just URL + sample for diagnostics.
                self._captured_screens.append({"url": u, "body": text})
                self._captured_search_meta.append({
                    "url": u,
                    "len": len(text),
                    "has_goods_card": "GOODS_CARD" in text,
                    "has_sno": '"sno"' in text,
                    "has_item_list": '"item_list"' in text,
                    "sample": text[:300],
                })
            except Exception as exc:  # noqa: BLE001
                logger.debug("search response capture skipped: {}", exc)

        page.on("response", _on_response)
        try:
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            except Exception as exc:
                raise RuntimeError(f"Ably search нээгдсэнгүй ({keyword!r}): {exc}") from exc

            time.sleep(2.5)

            # Scroll until we collect enough items OR no growth for N consecutive passes
            seen_count = 0
            stagnant = 0
            for i in range(max_scroll_passes):
                products_so_far = self._parse_captured_screens(
                    limit=target, category_label=keyword
                )
                if len(products_so_far) >= target:
                    break
                if len(products_so_far) == seen_count:
                    stagnant += 1
                    if stagnant >= 3:
                        logger.info(
                            "scroll stopped — no new items for 3 passes (have {})",
                            len(products_so_far),
                        )
                        break
                else:
                    stagnant = 0
                seen_count = len(products_so_far)
                page.evaluate("window.scrollBy(0, window.innerHeight * 1.6)")
                sleep_ms = random_human_delay_ms(900, 1800)
                time.sleep(sleep_ms / 1000)
                logger.trace("search scroll {}/{} (have {})", i + 1, max_scroll_passes, seen_count)
        finally:
            with suppress(Exception):
                page.remove_listener("response", _on_response)

        products = self._parse_captured_screens(limit=target, category_label=keyword)
        logger.info(
            "Ably search done: keyword={!r} got={} (target={}, captures={})",
            keyword, len(products), target, len(self._captured_screens),
        )
        # Diagnostic dump when nothing parsed — helps identify the right API URL
        if not products and (debug_dump or self._captured_search_meta):
            self._dump_search_diagnostics(keyword, debug_dump)
        return products

    def _dump_search_diagnostics(
        self, keyword: str, dump_path: Optional[str] = None
    ) -> None:
        """Write captured response metadata to docs/dev-notes for inspection."""
        from pathlib import Path
        out_dir = Path(dump_path) if dump_path else Path("docs/dev-notes")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"ably-search-capture-{keyword}.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(self._captured_search_meta, f, ensure_ascii=False, indent=2)
        # Also dump full bodies of promising responses (item_list / sno markers)
        promising_bodies = [
            cap for cap in self._captured_screens
            if '"item_list"' in cap["body"] or '"sno"' in cap["body"]
        ]
        if promising_bodies:
            bodies_file = out_dir / f"ably-search-bodies-{keyword}.json"
            with open(bodies_file, "w", encoding="utf-8") as f:
                json.dump(promising_bodies, f, ensure_ascii=False, indent=2)
            logger.warning("Full promising bodies dumped to {}", bodies_file)
        logger.warning(
            "scrape_search → 0 products. Captured {} responses dumped to {}",
            len(self._captured_search_meta), out_file,
        )
        # Also log any URL that contained product markers — strongest hint
        promising = [m for m in self._captured_search_meta
                     if m["has_goods_card"] or m["has_sno"] or m["has_item_list"]]
        if promising:
            logger.warning("Promising URLs (contain GOODS_CARD/sno/item_list):")
            for m in promising[:10]:
                logger.warning(
                    "  [{}] markers={{goods:{}, sno:{}, list:{}}}  {}",
                    m["len"], m["has_goods_card"], m["has_sno"],
                    m["has_item_list"], m["url"][:140],
                )
        else:
            logger.warning(
                "No captured response contained product markers. "
                "Top URL paths captured: {}",
                sorted({m["url"].split("?", 1)[0] for m in self._captured_search_meta})[:20],
            )

    # ------------------------------------------------------------------ #
    # Detail page enrichment (like + 구매중 + review)
    # ------------------------------------------------------------------ #
    # Compiled regex patterns for DOM-text fallback. Order matters — most
    # specific first. The Korean labels are searched alongside numeric values
    # appearing nearby (within ~30 chars).
    _DETAIL_PATTERNS: dict[str, list[re.Pattern[str]]] = {
        "likes": [
            re.compile(r"찜[^\d]{0,8}(\d[\d,]*)"),
            re.compile(r'"like_count"\s*:\s*(\d+)'),
            re.compile(r'"likes?"\s*:\s*(\d+)'),
        ],
        "buying_now": [
            re.compile(r"구매중[^\d]{0,8}(\d[\d,]*)"),
            re.compile(r'"buying_now"\s*:\s*(\d+)'),
            re.compile(r'"current_buy(?:ing)?(?:_count)?"\s*:\s*(\d+)'),
        ],
        "review_count": [
            re.compile(r"리뷰[^\d]{0,8}(\d[\d,]*)"),
            re.compile(r'"review_count"\s*:\s*(\d+)'),
            re.compile(r'"reviews?"\s*:\s*(\d+)'),
        ],
        "view_count": [
            re.compile(r"조회[^\d]{0,8}(\d[\d,]*)"),
            re.compile(r'"view_count"\s*:\s*(\d+)'),
        ],
    }

    @retry(
        retry=retry_if_exception_type((TimeoutError, RuntimeError)),
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=2, min=1, max=8),
        reraise=False,
    )
    def fetch_detail(
        self,
        product_url: str,
        *,
        go_back_after: bool = True,
    ) -> AblyDetailMetrics:
        """Detail page-руу очиж like + 구매중 + review-г татна.

        Strategy:
            1) `page.goto(product_url)` (back-navigation хадгалагдана)
            2) API response capture (`/api/v2/items/...` гэх мэт)
            3) `page.content()`-аас regex fallback
            4) `page.go_back()` — search үр дүн дээрээ буцна

        Returns:
            AblyDetailMetrics — олдоогүй field бол None.
        """
        if self._page is None:
            self.start()
        page = self._page
        assert page is not None

        captured: list[str] = []

        def _on_response(resp):
            try:
                # Likely detail-API endpoints
                u = resp.url
                if not any(seg in u for seg in ("/items/", "/goods/", "/api/v2/")):
                    return
                if resp.status != 200:
                    return
                body = resp.body()
                if not body:
                    return
                captured.append(body.decode("utf-8", errors="replace"))
            except Exception as exc:  # noqa: BLE001
                logger.debug("detail response capture skipped: {}", exc)

        page.on("response", _on_response)
        try:
            try:
                page.goto(product_url, wait_until="domcontentloaded", timeout=30_000)
            except Exception as exc:
                raise RuntimeError(f"detail нээгдсэнгүй: {exc}") from exc

            # Allow async chunks to load
            time.sleep(random_human_delay_ms(1500, 2500) / 1000)

            try:
                html = page.content()
            except Exception as exc:  # noqa: BLE001
                logger.debug("page.content() алдаа: {}", exc)
                html = ""
        finally:
            with suppress(Exception):
                page.remove_listener("response", _on_response)
            if go_back_after:
                with suppress(Exception):
                    page.go_back(wait_until="domcontentloaded", timeout=15_000)
                    time.sleep(0.6)

        metrics = self._parse_detail_metrics(html, captured)
        logger.debug(
            "detail metrics: like={} buying={} review={} view={}",
            metrics.likes, metrics.buying_now, metrics.review_count, metrics.view_count,
        )
        return metrics

    @classmethod
    def _parse_detail_metrics(
        cls, html: str, api_bodies: list[str]
    ) -> AblyDetailMetrics:
        """Extract numeric metrics from HTML + captured API JSON bodies."""
        haystacks = [s for s in (html, *api_bodies) if s]
        out = AblyDetailMetrics()
        for field_name, patterns in cls._DETAIL_PATTERNS.items():
            for hay in haystacks:
                value: Optional[int] = None
                for pat in patterns:
                    m = pat.search(hay)
                    if m:
                        try:
                            value = int(m.group(1).replace(",", ""))
                            break
                        except (ValueError, IndexError):
                            continue
                if value is not None:
                    setattr(out, field_name, value)
                    break
        return out

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _human_scroll(self, *, passes: int = 8) -> None:
        """Хүний шиг богино, олон pass-той scroll (pagination trigger хийнэ)."""
        page = self._page
        assert page is not None
        for i in range(passes):
            page.evaluate("window.scrollBy(0, window.innerHeight * 1.4)")
            sleep_ms = random_human_delay_ms(900, 1800)
            time.sleep(sleep_ms / 1000)
            logger.trace("scroll pass {}/{} ({}ms)", i + 1, passes, sleep_ms)


# ---------------------------------------------------------------------------
# CLI: `python -m src.tools.platforms.ably_scraper --limit 50 --out best.json`
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    from src.utils.logging import configure_logging

    configure_logging()

    parser = argparse.ArgumentParser(description="Ably Best scrape CLI")
    parser.add_argument("--limit", type=int, default=int(os.getenv("HOURLY_SCAN_LIMIT", "100")))
    parser.add_argument("--category", type=str, default=None,
                        help="Жишээ: 원피스, 상의, 하의, 아우터")
    parser.add_argument("--out", type=str, default=None, help="JSON хадгалах файл")
    parser.add_argument("--save-db", action="store_true", help="MSSQL руу хадгалах")
    parser.add_argument("--headless", action="store_true", help="Headless горимоор ажиллах")
    args = parser.parse_args()

    headless_arg = True if args.headless else None  # None = .env default

    with AblyScraper(headless=headless_arg) as scraper:
        items = scraper.scrape_best(limit=args.limit, category_label=args.category)

    payload = [asdict(p) for p in items]
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        logger.success("JSON хадгалав: {}", args.out)
    else:
        print(json.dumps(payload[:5], ensure_ascii=False, indent=2))
        logger.info("Эхний 5-ыг л харуулав ({} нийт)", len(payload))

    if args.save_db:
        from src.db import RankingSnapshotInput, get_db

        db = get_db()
        snapshots = [
            RankingSnapshotInput(
                platform="ably",
                position=p.rank or 0,
                product_url=p.url,
                category=p.category,
                product_name=p.title,
                price=p.price,
                seller_name=p.seller,
                image_url=p.image_url,
            )
            for p in items
        ]
        n = db.insert_snapshots_batch(snapshots)
        for p in items:
            db.upsert_product_by_url(
                source_url=p.url,
                source_platform="ably",
                ably_price=p.price,
                status="Spotted",
            )
        logger.success("DB-д {} snapshot + product upsert хийлээ.", n)
