"""trend_hunter.py — TrendHunter Agent.

Цаг тутамд нэг л удаа дуудагдах "хатуу хийдэг" агент:

1. Ably Best 100-ыг (.env-д тодорхойлсон бүх category-аар) scrape хийнэ.
2. Snapshots-ыг `RankingSnapshots` хүснэгтэд batch insert хийнэ.
3. `Products` хүснэгтэд URL-ээр upsert хийнэ.
   * Шинэ entrant бол `Status='Spotted'` тэмдэглэж log болон email явуулна.
   * Position 24 цагт 10+ позиц өөрчлөгдсөн бараануудад "BIG MOVE" мэдэгдэнэ.
4. `SystemLogs`-д ажиллагааны товч лог үлдээнэ.

CLI:
    python -m src.agents.trend_hunter
    python -m src.agents.trend_hunter --categories 전체,원피스 --limit 50
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import RankingSnapshotInput, get_db
from src.knowledge.seasonal import SeasonalFilter, SeasonalVerdict, get_current_season
from src.tools.integrations import send_email
from src.tools.platforms.ably_scraper import AblyProduct, AblyScraper
from src.utils.logging import configure_logging

load_dotenv()

# ---------------------------------------------------------------------------
# Constants / Config
# ---------------------------------------------------------------------------
DEFAULT_CATEGORIES = ["전체"]
SOURCE_NAME = "TrendHunter"
PLATFORM = "ably"

BIG_MOVE_THRESHOLD = 10  # 24 цагт 10+ позиц өөрчлөгдвөл alert

# Seasonal filter modes (ENV: SEASONAL_FILTER_MODE)
SEASONAL_MODE_OFF = "off"               # no tagging, no filtering
SEASONAL_MODE_TAG = "tag_only"          # tag all, persist, never skip
SEASONAL_MODE_DROP = "skip_out_of_season"  # tag all, skip Products upsert for out-of-season
_VALID_SEASONAL_MODES = {SEASONAL_MODE_OFF, SEASONAL_MODE_TAG, SEASONAL_MODE_DROP}

# ---------------------------------------------------------------------------
# Result DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class CategoryResult:
    category: str
    products_scraped: int
    new_entrants: int
    big_moves: int
    in_season: int = 0
    out_of_season: int = 0
    seasonal_skipped: int = 0  # upsert skipped due to SEASONAL_MODE_DROP


@dataclass(slots=True)
class TrendScanResult:
    started_at: datetime
    finished_at: datetime
    categories: list[CategoryResult] = field(default_factory=list)
    total_products: int = 0
    total_new_entrants: int = 0
    total_big_moves: int = 0
    total_in_season: int = 0
    total_out_of_season: int = 0
    total_seasonal_skipped: int = 0
    season: Optional[str] = None
    errors: list[str] = field(default_factory=list)

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        lines = [
            f"TrendHunter scan finished in {self.duration_s:.1f}s",
            f"  - {len(self.categories)} categories",
            f"  - {self.total_products} products",
            f"  - {self.total_new_entrants} new entrants",
            f"  - {self.total_big_moves} big moves",
        ]
        if self.season:
            lines.append(
                f"  - season={self.season}  "
                f"in-season={self.total_in_season}  "
                f"out-of-season={self.total_out_of_season}  "
                f"skipped={self.total_seasonal_skipped}"
            )
        if self.errors:
            lines.append(f"  - {len(self.errors)} errors:")
            for e in self.errors:
                lines.append(f"      * {e}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class TrendHunter:
    """Ably Best 100-аас trend detect хийх агент."""

    def __init__(
        self,
        *,
        categories: Optional[list[str]] = None,
        limit_per_category: int = 100,
        scraper: Optional[AblyScraper] = None,
        notify_new_entrants: bool = True,
        seasonal_filter: Optional[SeasonalFilter] = None,
        seasonal_mode: Optional[str] = None,
    ) -> None:
        self.categories = categories or self._categories_from_env()
        self.limit = limit_per_category
        self._scraper = scraper
        self._owns_scraper = scraper is None
        self.notify = notify_new_entrants
        self.db = get_db()

        self.seasonal_mode = (
            seasonal_mode
            or os.getenv("SEASONAL_FILTER_MODE", SEASONAL_MODE_TAG)
        ).lower()
        if self.seasonal_mode not in _VALID_SEASONAL_MODES:
            logger.warning(
                "Unknown SEASONAL_FILTER_MODE={!r}. Falling back to {!r}.",
                self.seasonal_mode, SEASONAL_MODE_TAG,
            )
            self.seasonal_mode = SEASONAL_MODE_TAG

        if self.seasonal_mode == SEASONAL_MODE_OFF:
            self._seasonal = None
        else:
            try:
                self._seasonal = seasonal_filter or SeasonalFilter()
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "SeasonalFilter initialisation failed ({}). Disabling seasonal tagging.",
                    exc,
                )
                self._seasonal = None
                self.seasonal_mode = SEASONAL_MODE_OFF

    @staticmethod
    def _categories_from_env() -> list[str]:
        raw = os.getenv("ABLY_CATEGORIES", "")
        cats = [c.strip() for c in raw.split(",") if c.strip()]
        return cats or DEFAULT_CATEGORIES

    # ------------------------------------------------------------------ #
    # Public entry point
    # ------------------------------------------------------------------ #
    def run(self) -> TrendScanResult:
        result = TrendScanResult(
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
            season=self._seasonal.season if self._seasonal else None,
        )

        if self._scraper is None:
            self._scraper = AblyScraper()
            self._scraper.start()

        try:
            for category in self.categories:
                cat_result = self._scan_category(category)
                result.categories.append(cat_result)
                result.total_products += cat_result.products_scraped
                result.total_new_entrants += cat_result.new_entrants
                result.total_big_moves += cat_result.big_moves
                result.total_in_season += cat_result.in_season
                result.total_out_of_season += cat_result.out_of_season
                result.total_seasonal_skipped += cat_result.seasonal_skipped
        except Exception as exc:  # noqa: BLE001
            logger.exception("TrendHunter run-д алдаа гарлаа.")
            result.errors.append(str(exc))
        finally:
            if self._owns_scraper and self._scraper is not None:
                self._scraper.close()
            result.finished_at = datetime.now(timezone.utc)

        # Эцсийн товч лог
        summary = result.summary()
        logger.info(summary)
        self.db.log("INFO", summary, source=SOURCE_NAME)

        # Critical алдаа гарвал email
        if result.errors and self.notify:
            send_email(
                subject=f"[VerCom] TrendHunter ALERT — {len(result.errors)} error(s)",
                body=summary,
            )
        return result

    # ------------------------------------------------------------------ #
    # Per-category scan
    # ------------------------------------------------------------------ #
    def _scan_category(self, category: str) -> CategoryResult:
        logger.info("=== Category: {} ===", category)
        cat_label = None if category in ("전체", "all", "ALL") else category

        try:
            products = self._scraper.scrape_best(  # type: ignore[union-attr]
                limit=self.limit, category_label=cat_label
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("{} category scrape амжилтгүй: {}", category, exc)
            self.db.log(
                "ERROR",
                f"Category {category} scrape failed: {exc}",
                source=SOURCE_NAME,
            )
            return CategoryResult(category=category, products_scraped=0,
                                  new_entrants=0, big_moves=0)

        # 1) ЭХЛЭЭД previous snapshot-ууд capture хийнэ (batch insert-ээс өмнө!)
        #    Энэ нь big-move detection-д хуучин position-той харьцуулах боломжийг өгнө.
        previous_by_url: dict[str, Any] = {}
        for p in products:
            prev = self.db.latest_snapshot(p.url, platform=PLATFORM)
            if prev is not None:
                previous_by_url[p.url] = prev

        # 2) Seasonal evaluate — snapshot-с өмнө (per-product verdict-ийг дараа ашиглана)
        verdicts_by_url: dict[str, SeasonalVerdict] = {}
        in_season = 0
        out_of_season = 0
        if self._seasonal is not None:
            for p in products:
                v = self._seasonal.evaluate(p.url, p.title or "")
                verdicts_by_url[p.url] = v
                if v.effective_polarity == "Include":
                    in_season += 1
                elif v.effective_polarity == "Exclude":
                    out_of_season += 1
                # Persist tags (all tags, include + exclude)
                all_tags = v.include_tags + v.exclude_tags
                if all_tags:
                    try:
                        self._seasonal.persist(p.url, None, all_tags)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("Seasonal tag persist failed for {}: {}", p.url[:60], exc)

        # 3) Snapshots batch insert (all products, regardless of season — history is valuable)
        snapshots = [
            RankingSnapshotInput(
                platform=PLATFORM,
                position=p.rank or 0,
                product_url=p.url,
                category=category,
                product_name=p.title,
                price=p.price,
                seller_name=p.seller,
                image_url=p.image_url,
            )
            for p in products
        ]
        self.db.insert_snapshots_batch(snapshots)

        # 4) Per-product upsert + new entrant / big move detection
        new_entrants = 0
        big_moves = 0
        seasonal_skipped = 0
        for p in products:
            verdict = verdicts_by_url.get(p.url)

            # Seasonal drop decision — skip Products upsert if out-of-season
            if (
                self.seasonal_mode == SEASONAL_MODE_DROP
                and verdict is not None
                and verdict.effective_polarity == "Exclude"
            ):
                seasonal_skipped += 1
                logger.debug(
                    "[skip-season] rank={} {!r} excluded by: {}",
                    p.rank, (p.title or "")[:40],
                    [t.keyword for t in verdict.exclude_tags],
                )
                continue

            previous = previous_by_url.get(p.url)
            _pid, is_new = self.db.upsert_product_by_url(
                source_url=p.url,
                source_platform=PLATFORM,
                ably_price=p.price,
                status="Spotted",
                product_name=p.title or None,
            )
            if is_new:
                new_entrants += 1
                season_hint = (
                    f" [season={verdict.effective_polarity}]"
                    if verdict and verdict.effective_polarity else ""
                )
                logger.success(
                    "🆕 NEW ENTRANT [{}] rank={} title={!r}{}",
                    category, p.rank, p.title, season_hint,
                )
                self.db.log(
                    "INFO",
                    f"NEW ENTRANT cat={category} rank={p.rank} title={p.title!r}{season_hint}",
                    source=SOURCE_NAME,
                )
            elif previous and p.rank:
                delta = previous.position - p.rank  # эерэг бол up
                if abs(delta) >= BIG_MOVE_THRESHOLD:
                    big_moves += 1
                    direction = "↑" if delta > 0 else "↓"
                    logger.info(
                        "{} BIG MOVE [{}] {}→{} ({:+d}) {!r}",
                        direction, category, previous.position, p.rank, delta,
                        p.title,
                    )

        if new_entrants and self.notify:
            send_email(
                subject=f"[VerCom] {new_entrants} new entrants in {category}",
                body=f"TrendHunter category={category} өдөр шинэ {new_entrants} bara олов.",
            )

        return CategoryResult(
            category=category,
            products_scraped=len(products),
            new_entrants=new_entrants,
            big_moves=big_moves,
            in_season=in_season,
            out_of_season=out_of_season,
            seasonal_skipped=seasonal_skipped,
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse

    configure_logging()

    parser = argparse.ArgumentParser(description="TrendHunter agent")
    parser.add_argument("--categories", type=str, default=None,
                        help="Comma-separated, default: ABLY_CATEGORIES from .env")
    parser.add_argument("--limit", type=int, default=int(os.getenv("HOURLY_SCAN_LIMIT", "100")))
    parser.add_argument("--no-email", action="store_true", help="Имэйл явуулахгүй")
    args = parser.parse_args()

    cats = [c.strip() for c in args.categories.split(",")] if args.categories else None
    agent = TrendHunter(
        categories=cats,
        limit_per_category=args.limit,
        notify_new_entrants=not args.no_email,
    )
    out = agent.run()
    print("\n" + out.summary())
