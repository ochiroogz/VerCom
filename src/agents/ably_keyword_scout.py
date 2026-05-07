"""ably_keyword_scout.py — AblyKeywordScout Agent (Phase 1, 2026-05-02).

Зорилго:
    DB-д хадгалсан keyword бүрээр Ably search хийж, **rank 100-300 window-аас**
    business-rule-аар pre-filter дамжуулсан 100 барааны detail page-ийг
    enrich (like / 구매중 / review) болгож, scoring-аар top 20-ыг
    `KeywordSearchResults` хүснэгтэд хадгална.

Pipeline:
    1) Active keyword load
    2) per keyword:
         a) scrape_search → 300 items (POPULAR sorted, server-side price filter)
         b) Window slice [rank_from, rank_to)  ← skip top — saturated
         c) Stage 1 filter — RuleEngine.sourcing_pass (brand/logo/printing)
         d) Even-sample to detail_limit
         e) fetch_detail loop — like / 구매중 / review (1 tab, page.go_back)
         f) Score (log10-weighted), sort, take final_top
         g) Insert KeywordSearchResults batch

CLI:
    python -m src.agents.ably_keyword_scout --keyword "원피스" --dry-run
    python -m src.agents.ably_keyword_scout --brand F_BRAND --top 20
    python -m src.agents.ably_keyword_scout --keyword-id 5 --no-detail   # smoke
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Sequence

from dotenv import load_dotenv
from loguru import logger

from src.db import KeywordSearchResultInput, get_db
from src.db.db_manager import KeywordRow
from src.knowledge import get_rules, load_brand
from src.knowledge.rules import RuleEngine
from src.tools.platforms.ably_scraper import (
    AblyDetailMetrics,
    AblyProduct,
    AblyScraper,
)
from src.utils.logging import configure_logging

load_dotenv()

SOURCE_NAME = "AblyKeywordScout"
PLATFORM = "ably"


# ---------------------------------------------------------------------------
# Result DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class KeywordScoutResult:
    keyword_id: int
    term: str
    fetched: int = 0           # items returned from search
    in_window: int = 0         # items in rank-from..rank-to
    passed_filter: int = 0     # passed Stage 1 (sourcing rules)
    sampled: int = 0           # detail-clicked
    saved: int = 0             # final top-N persisted
    rejection_breakdown: dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None

    def summary(self) -> str:
        line = (
            f"[{self.term}] fetched={self.fetched} window={self.in_window} "
            f"filtered={self.passed_filter} sampled={self.sampled} saved={self.saved}"
        )
        if self.error:
            line += f"  ERROR={self.error}"
        return line


@dataclass(slots=True)
class ScoutResult:
    started_at: datetime
    finished_at: datetime
    per_keyword: list[KeywordScoutResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    @property
    def total_saved(self) -> int:
        return sum(k.saved for k in self.per_keyword)

    def summary(self) -> str:
        lines = [
            f"AblyKeywordScout finished in {self.duration_s:.1f}s",
            f"  - keywords: {len(self.per_keyword)}",
            f"  - total saved: {self.total_saved}",
        ]
        for kr in self.per_keyword:
            lines.append("  - " + kr.summary())
        if self.errors:
            lines.append(f"  - errors: {len(self.errors)}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class AblyKeywordScout:
    """Keyword search → window → filter → enrich → score → top-N persist."""

    # Score weights (sum = 1.0). 2026-05+: 구매중 нь зөвхөн live event
    # бараанд ирдэг тул жижигрүүлж, sell_count + review хоёрыг бодит борлуулалтын
    # signal болгон үндсэн жинг тэдэнд хуваарилав.
    WEIGHTS = {
        "like":         0.30,   # 찜 — long-tail interest
        "sell_count":   0.30,   # Нийт борлуулалт — хамгийн чухал бизнес signal
        "review":       0.10,   # Review count — нийгмийн нотолгоо
        "buying_now":   0.10,   # Live counter — bonus, ихэвчлэн алга
        "rank_inverse": 0.15,   # Search popularity rank
        "discount":     0.05,   # Discount tilt — слабый signal
    }

    def __init__(
        self,
        *,
        brand_code: Optional[str] = None,
        keyword_terms: Optional[list[str]] = None,
        keyword_ids: Optional[list[int]] = None,
        scraper: Optional[AblyScraper] = None,
        dry_run: bool = False,
        no_detail: bool = False,
        interactive_unlock: bool = False,
        window_overrides: Optional[dict[str, int]] = None,
    ) -> None:
        self.brand_code = brand_code or os.getenv("DEFAULT_BRAND") or None
        self.keyword_terms = keyword_terms
        self.keyword_ids = keyword_ids
        self.dry_run = dry_run
        self.no_detail = no_detail
        self.interactive_unlock = interactive_unlock
        self.db = get_db()
        self.rules = get_rules()
        self.window = RuleEngine.ably_search_window(window_overrides)
        self._scraper = scraper
        self._owns_scraper = scraper is None
        self._brand_id: Optional[int] = None
        if self.brand_code:
            try:
                brand = load_brand(self.brand_code)
                self._brand_id = brand.brand_id
            except Exception as exc:  # noqa: BLE001
                logger.warning("Brand {} loadхэд алдаа: {}", self.brand_code, exc)

    # ------------------------------------------------------------------ #
    # Public entry
    # ------------------------------------------------------------------ #
    def run(self) -> ScoutResult:
        result = ScoutResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )
        try:
            keywords = self._resolve_keywords()
            if not keywords:
                logger.warning("Идэвхтэй keyword олдсонгүй (brand={})", self.brand_code)
                return self._finalize(result)

            if self._scraper is None:
                self._scraper = AblyScraper()
                self._scraper.start()

            if self.interactive_unlock:
                self._do_interactive_unlock(keywords[0].term)

            for kw in keywords:
                kr = self._scout_keyword(kw)
                result.per_keyword.append(kr)
                if kr.error:
                    result.errors.append(f"{kw.term}: {kr.error}")
        except Exception as exc:  # noqa: BLE001
            logger.exception("AblyKeywordScout run-д алдаа")
            result.errors.append(str(exc))
        finally:
            if self._owns_scraper and self._scraper is not None:
                self._scraper.close()
        return self._finalize(result)

    # ------------------------------------------------------------------ #
    # Keyword loading
    # ------------------------------------------------------------------ #
    def _resolve_keywords(self) -> list[KeywordRow]:
        # Explicit terms / IDs override DB lookup
        if self.keyword_terms:
            resolved: list[KeywordRow] = []
            for term in self.keyword_terms:
                kid, _ = self.db.upsert_keyword(
                    term=term, brand_id=self._brand_id, source="manual",
                )
                resolved.append(KeywordRow(
                    keyword_id=kid, brand_id=self._brand_id, term=term,
                    normalized_term=term.strip().lower(), source="manual",
                    is_active=True, last_scan_at=None,
                ))
            return resolved
        if self.keyword_ids:
            return [
                kw for kw in self.db.list_active_keywords(brand_id=self._brand_id)
                if kw.keyword_id in set(self.keyword_ids)
            ]
        return self.db.list_active_keywords(brand_id=self._brand_id)

    # ------------------------------------------------------------------ #
    # Per-keyword pipeline
    # ------------------------------------------------------------------ #
    def _scout_keyword(self, kw: KeywordRow) -> KeywordScoutResult:
        kr = KeywordScoutResult(keyword_id=kw.keyword_id, term=kw.term)
        try:
            # (a) Scrape search
            target = self.window["rank_to"]
            assert self._scraper is not None
            items = self._scraper.scrape_search(
                kw.term,
                target=target,
                min_price=self.window["min_price"],
                max_price=self.window["max_price"],
                sorting="POPULAR",
            )
            kr.fetched = len(items)
            if not items:
                kr.error = "no items returned"
                return kr

            # (b) Window slice — original raw rank order preserved
            window_items = items[self.window["rank_from"] : self.window["rank_to"]]
            kr.in_window = len(window_items)

            # (c) Stage 1 filter
            passed: list[tuple[int, AblyProduct]] = []
            for idx_in_window, item in enumerate(window_items):
                ok, reasons = self.rules.sourcing_pass(
                    product_name=item.title or "",
                    description="",  # search card-д description байхгүй
                    brand=item.market_name,
                )
                if ok:
                    passed.append((idx_in_window, item))
                else:
                    primary = reasons[0].split(":")[0]
                    kr.rejection_breakdown[primary] = (
                        kr.rejection_breakdown.get(primary, 0) + 1
                    )
            kr.passed_filter = len(passed)
            if not passed:
                logger.warning("[{}] all items filtered out", kw.term)
                return kr

            # (d) Even-sample to detail_limit
            sampled = self._even_sample(passed, self.window["detail_limit"])
            kr.sampled = len(sampled)

            # (e) Detail enrichment
            if self.no_detail:
                logger.info("[{}] --no-detail: skipping fetch_detail", kw.term)
                enriched = sampled
            else:
                enriched = self._enrich_with_detail(sampled, kw.term)

            # (f) Score and rank
            window_size = max(1, kr.in_window)
            scored = []
            for idx_in_window, item in enriched:
                score, breakdown = self._score(item, idx_in_window, window_size)
                scored.append((score, breakdown, idx_in_window, item))
            scored.sort(key=lambda x: x[0], reverse=True)
            top = scored[: self.window["final_top"]]

            # (g) Persist
            if not self.dry_run:
                inputs = self._build_inputs(kw, top)
                self.db.insert_keyword_results_batch(inputs)
                self.db.mark_keyword_scanned(kw.keyword_id)
            kr.saved = len(top)

            logger.info(kr.summary())
        except Exception as exc:  # noqa: BLE001
            logger.exception("[{}] scout failed", kw.term)
            kr.error = str(exc)
        return kr

    # ------------------------------------------------------------------ #
    # Interactive unlock (one-shot, in same browser session as scout)
    # ------------------------------------------------------------------ #
    def _do_interactive_unlock(self, first_keyword: str) -> None:
        """Browser-аа нээхдээ first keyword-ийн search-руу нэвтэрч user-аас
        Cloudflare шалгуулахыг хүсэж Enter хүлээнэ. Дараа нь scout уг session-ыг
        үргэлжлүүлж бүх keyword-ийг scrape хийнэ. Lockfile асуудал гарахгүй —
        нэг л Chrome process нь нээгдэж scout дуустал хадгалагдана.
        """
        from urllib.parse import quote

        assert self._scraper is not None
        assert self._scraper._page is not None
        url = AblyScraper.SEARCH_URL_TEMPLATE.format(
            keyword=quote(first_keyword, safe=""),
            min_price=self.window["min_price"],
            max_price=self.window["max_price"],
            sorting="POPULAR",
        )
        logger.info("[unlock] navigating to {}", url)
        try:
            self._scraper._page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[unlock] initial goto алдаа: {}", exc)

        # ASCII-only, чтобы избежать UnicodeEncodeError на cp949 / korean console
        sep = "=" * 60
        msg = (
            f"\n{sep}\n CLOUDFLARE UNLOCK\n{sep}\n"
            "In the browser window:\n"
            "  1) Click 'I am human' if Cloudflare challenge appears\n"
            "  2) Wait until search result grid (product cards) is fully loaded\n"
            "  3) Return here and press Enter -> scout will continue\n"
            f"{sep}\n"
        )
        try:
            sys.stdout.write(msg)
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            logger.info("[unlock] CLOUDFLARE UNLOCK prompt (stdout write failed)")
        try:
            input("\n>>> Press Enter to continue: ")
        except EOFError:
            logger.warning("[unlock] EOF - interactive prompt could not wait")

    # ------------------------------------------------------------------ #
    # Stage helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _even_sample(
        passed: list[tuple[int, AblyProduct]], limit: int
    ) -> list[tuple[int, AblyProduct]]:
        if len(passed) <= limit:
            return passed
        step = len(passed) / limit
        return [passed[int(i * step)] for i in range(limit)]

    def _enrich_with_detail(
        self, sampled: list[tuple[int, AblyProduct]], term: str
    ) -> list[tuple[int, AblyProduct]]:
        out: list[tuple[int, AblyProduct]] = []
        assert self._scraper is not None
        for n, (idx, item) in enumerate(sampled, start=1):
            try:
                metrics: AblyDetailMetrics = self._scraper.fetch_detail(item.url)
                if metrics is not None:
                    if metrics.likes is not None:
                        item.likes = metrics.likes
                    if metrics.buying_now is not None:
                        item.buying_now = metrics.buying_now
                    if metrics.review_count is not None:
                        item.review_count = metrics.review_count
                    if metrics.view_count is not None:
                        item.view_count = metrics.view_count
                    if metrics.sell_count is not None:
                        item.sell_count = metrics.sell_count
                    if metrics.market_favorites is not None:
                        item.market_favorites = metrics.market_favorites
                    if metrics.market_satisfaction is not None:
                        item.market_satisfaction = metrics.market_satisfaction
                    if metrics.market_sno is not None:
                        item.market_sno = metrics.market_sno
            except Exception as exc:  # noqa: BLE001
                logger.warning("[{}] detail {}/{} failed: {}", term, n, len(sampled), exc)
            out.append((idx, item))
            if n % 25 == 0:
                logger.info("[{}] detail progress {}/{}", term, n, len(sampled))
        return out

    def _score(
        self, item: AblyProduct, idx_in_window: int, window_size: int
    ) -> tuple[float, dict[str, float]]:
        likes = item.likes or 0
        buying = item.buying_now or 0
        sell_count = item.sell_count or 0
        review = item.review_count or 0
        discount = item.discount_rate or 0

        # log10(1+x) — diminishing returns, тэгэхэд 0 утга normalize
        like_c = math.log10(1 + likes)
        buy_c = math.log10(1 + buying)
        sell_c = math.log10(1 + sell_count)
        review_c = math.log10(1 + review)
        rank_c = 1.0 - (idx_in_window / window_size)
        disc_c = max(0.0, min(1.0, discount / 100.0))

        w = self.WEIGHTS
        breakdown = {
            "like":         w["like"]         * like_c,
            "sell_count":   w["sell_count"]   * sell_c,
            "review":       w["review"]       * review_c,
            "buying_now":   w["buying_now"]   * buy_c,
            "rank_inverse": w["rank_inverse"] * rank_c,
            "discount":     w["discount"]     * disc_c,
        }
        score = sum(breakdown.values())
        return score, breakdown

    def _build_inputs(
        self,
        kw: KeywordRow,
        top: Sequence[tuple[float, dict[str, float], int, AblyProduct]],
    ) -> list[KeywordSearchResultInput]:
        inputs: list[KeywordSearchResultInput] = []
        for final_rank, (score, breakdown, idx_in_window, item) in enumerate(top, start=1):
            raw = {
                "search_rank_original": item.rank,
                "search_rank_in_window": idx_in_window,
                "discount_rate": item.discount_rate,
                "like": item.likes,
                "buying_now": item.buying_now,
                "review_count": item.review_count,
                "view_count": item.view_count,
                "sell_count": item.sell_count,
                "market_favorites": item.market_favorites,
                "market_satisfaction": item.market_satisfaction,
                "market_sno": item.market_sno,
                "market_name": item.market_name,
                "score_breakdown": breakdown,
                "weights": self.WEIGHTS,
            }
            inputs.append(KeywordSearchResultInput(
                keyword_id=kw.keyword_id,
                brand_id=kw.brand_id,
                platform=PLATFORM,
                rank=final_rank,
                search_rank_original=item.rank,
                search_rank_in_window=idx_in_window,
                product_url=item.url,
                product_sno=item.sno,
                product_name=item.title,
                price=item.price,
                discount_rate=item.discount_rate,
                likes=item.likes,
                buying_now=item.buying_now,
                review_count=item.review_count,
                view_count=item.view_count,
                sell_count=item.sell_count,
                market_favorites=item.market_favorites,
                market_satisfaction=item.market_satisfaction,
                market_sno=item.market_sno,
                market_name=item.market_name,
                score=score,
                raw_signals=json.dumps(raw, ensure_ascii=False),
            ))
        return inputs

    # ------------------------------------------------------------------ #
    # Finalize
    # ------------------------------------------------------------------ #
    def _finalize(self, result: ScoutResult) -> ScoutResult:
        result.finished_at = datetime.now(timezone.utc)
        summary = result.summary()
        logger.info(summary)
        try:
            self.db.log("INFO", summary, source=SOURCE_NAME)
        except Exception:  # noqa: BLE001
            pass
        return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    configure_logging()

    parser = argparse.ArgumentParser(description="AblyKeywordScout agent")
    parser.add_argument("--brand", type=str, default=None,
                        help="Brand code (default = .env DEFAULT_BRAND)")
    parser.add_argument("--keyword", action="append", default=None,
                        help="Keyword(s) to scan (repeatable). Override DB list.")
    parser.add_argument("--keyword-id", type=int, action="append", default=None,
                        help="Keyword ID(s) (repeatable). Override DB list.")
    parser.add_argument("--top", type=int, default=None,
                        help="Override final_top (window['final_top'])")
    parser.add_argument("--rank-from", type=int, default=None)
    parser.add_argument("--rank-to", type=int, default=None)
    parser.add_argument("--detail-limit", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true",
                        help="DB write skip — output only")
    parser.add_argument("--no-detail", action="store_true",
                        help="fetch_detail-ийг алгасах (smoke / fast iter)")
    parser.add_argument("--interactive-unlock", action="store_true",
                        help="Browser-ыг нээгээд эхний search хуудаст оруулж "
                             "user-аас Cloudflare шалгуулахыг хүснэ — Enter "
                             "дарсны дараа scout үргэлжилнэ")
    args = parser.parse_args()

    overrides: dict[str, int] = {}
    if args.top is not None:
        overrides["final_top"] = args.top
    if args.rank_from is not None:
        overrides["rank_from"] = args.rank_from
    if args.rank_to is not None:
        overrides["rank_to"] = args.rank_to
    if args.detail_limit is not None:
        overrides["detail_limit"] = args.detail_limit

    agent = AblyKeywordScout(
        brand_code=args.brand,
        keyword_terms=args.keyword,
        keyword_ids=args.keyword_id,
        dry_run=args.dry_run,
        no_detail=args.no_detail,
        interactive_unlock=args.interactive_unlock,
        window_overrides=overrides or None,
    )
    out = agent.run()
    print("\n" + out.summary())
