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
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from dotenv import load_dotenv
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from src.utils.stealth import (
    build_stealth_context_kwargs,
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
        # Persistent context — Cloudflare-д "анх удаа" биш гэж харагддаг
        self._browser_context = self._pw.chromium.launch_persistent_context(
            user_data_dir=user_data_dir(),
            headless=self.headless,
            args=chromium_launch_args(),
            **kwargs,
        )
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
