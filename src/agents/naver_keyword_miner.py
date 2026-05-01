"""Naver keyword miner agent.

Pipeline:
    1. Take one best keyword (DataLab / manual list).
    2. Collect a **pool** of list-page candidates (default 350, not "first 100 only").
    3. Open **each product in the pool** on the detail page and parse 구매중 / 찜 / 리뷰.
    4. Score by **purchase + like + reviews**; if 구매 or 찜 exists, **search list rank
       is ignored** so the final top 100 reflects real demand, not Naver's sort order.
    5. Persist all scored rows; mark top ``top_n`` as selected.

Env (optional):
    NAVER_DETAIL_POOL — max detail visits per keyword (default 350).
    NAVER_ZERO_SEARCH_RANK_WHEN_SOCIAL — default true (popularity-first ranking).
    NAVER_REQUIRE_DETAIL_SIGNALS — if true, only rows with purchase or 찜 enter top-N
    (remainder filled from full list if too few have signals).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

from dotenv import load_dotenv
from loguru import logger

load_dotenv()

from src.db import get_db
from src.tools.platforms.naver_scraper import NaverProductCandidate, NaverShoppingScraper
from src.utils.logging import configure_logging


SOURCE_NAME = "NaverKeywordMiner"
PLATFORM = "naver_shopping"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "y", "on")


def _effective_detail_limit(candidate_limit: int, detail_limit: Optional[int]) -> int:
    """Open detail for up to this many list candidates (구매중/찜 parse)."""
    if detail_limit is not None:
        return min(int(detail_limit), candidate_limit)
    pool_raw = os.getenv("NAVER_DETAIL_POOL", "").strip()
    default_pool = int(pool_raw) if pool_raw else 350
    return min(max(default_pool, 1), candidate_limit)


@dataclass(frozen=True, slots=True)
class PreviousNaverSignal:
    product_url: str
    search_rank: Optional[int] = None
    selected_rank: Optional[int] = None
    purchase_count: Optional[int] = None
    like_count: Optional[int] = None
    review_count: Optional[int] = None
    final_score: Optional[float] = None


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    purchase_score: float
    like_score: float
    review_score: float
    rating_score: float
    search_rank_score: float
    price_sanity_score: float
    momentum_score: float
    final_score: float

    def as_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass(slots=True)
class ScoredNaverProduct:
    candidate: NaverProductCandidate
    base_score: float
    momentum_score: float
    final_score: float
    breakdown: ScoreBreakdown
    previous_score: Optional[float] = None
    score_delta: Optional[float] = None
    previous_search_rank: Optional[int] = None
    search_rank_delta: Optional[int] = None
    purchase_delta: Optional[int] = None
    like_delta: Optional[int] = None
    review_delta: Optional[int] = None
    selected_rank: Optional[int] = None


@dataclass(slots=True)
class NaverKeywordRunResult:
    keyword: str
    started_at: datetime
    finished_at: datetime
    candidates_found: int
    details_scraped: int
    selected: list[ScoredNaverProduct] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    run_id: Optional[int] = None

    @property
    def duration_s(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def summary(self) -> str:
        return (
            f"NaverKeywordMiner keyword={self.keyword!r} "
            f"found={self.candidates_found} detailed={self.details_scraped} "
            f"selected={len(self.selected)} errors={len(self.errors)} "
            f"duration={self.duration_s:.1f}s"
        )


def normalize_keyword(keyword: str) -> str:
    return " ".join((keyword or "").strip().lower().split())


def _log_norm(value: Optional[int], cap: int) -> float:
    if value is None or value <= 0:
        return 0.0
    return min(math.log1p(value) / math.log1p(cap), 1.0)


def _rank_score(rank: int, max_rank: int) -> float:
    if rank <= 0 or max_rank <= 1:
        return 0.0
    clamped = min(rank, max_rank)
    return max(0.0, 1.0 - ((clamped - 1) / max_rank))


def _price_sanity_score(price: Optional[int]) -> float:
    """Small guardrail: reward plausible fashion prices, penalize extremes."""
    if price is None or price <= 0:
        return 1.0
    if 8_000 <= price <= 120_000:
        return 2.0
    if 5_000 <= price <= 180_000:
        return 1.0
    return -2.0


def _has_social_signals(candidate: NaverProductCandidate) -> bool:
    """Detail/list page-аас авсан 구매중 эсвэл 찜 тоо байвал True."""
    p = candidate.purchase_count
    l = candidate.like_count
    return (p is not None and p > 0) or (l is not None and l > 0)


def score_candidate(
    candidate: NaverProductCandidate,
    *,
    previous: Optional[PreviousNaverSignal] = None,
    max_rank: int = 1000,
    zero_search_rank_when_social: bool = True,
) -> ScoredNaverProduct:
    """Score one product using popularity plus previous-day momentum.

    When ``zero_search_rank_when_social`` is True and 구매/찜 тоо байвал,
    жагсаалтын эхний 100-ийн байрлалыг эрэмбэнд бараг ашиглахгүй — хэрэглэгчийн
    шаардлагаар "жинхэнэ топ" нь detail-ийн social proof-оор тодорно.
    """
    purchase_score = _log_norm(candidate.purchase_count, 2_000) * 45
    like_score = _log_norm(candidate.like_count, 10_000) * 22
    review_score = _log_norm(candidate.review_count, 2_000) * 13
    rating_score = ((candidate.review_rating or 0) / 5.0) * 4 if candidate.review_rating else 0.0
    if zero_search_rank_when_social and _has_social_signals(candidate):
        search_rank_score = 0.0
    else:
        search_rank_score = _rank_score(candidate.search_rank, max_rank) * 10
    price_sanity_score = _price_sanity_score(candidate.price)

    base_score = (
        purchase_score
        + like_score
        + review_score
        + rating_score
        + search_rank_score
        + price_sanity_score
    )

    momentum_score = 0.0
    previous_score = None
    score_delta = None
    previous_search_rank = None
    search_rank_delta = None
    purchase_delta = None
    like_delta = None
    review_delta = None

    if previous is not None:
        previous_score = previous.final_score
        if previous.final_score is not None:
            score_delta = base_score - previous.final_score
            momentum_score += max(min(score_delta * 0.25, 6.0), -6.0)

        previous_search_rank = previous.search_rank
        if previous.search_rank:
            search_rank_delta = previous.search_rank - candidate.search_rank
            momentum_score += max(min(search_rank_delta / 25.0, 4.0), -4.0)

        purchase_delta = _delta(candidate.purchase_count, previous.purchase_count)
        like_delta = _delta(candidate.like_count, previous.like_count)
        review_delta = _delta(candidate.review_count, previous.review_count)
        momentum_score += _positive_delta_score(purchase_delta, cap=500, weight=5.0)
        momentum_score += _positive_delta_score(like_delta, cap=1000, weight=3.0)
        momentum_score += _positive_delta_score(review_delta, cap=300, weight=2.0)

        if (purchase_delta or 0) < 0 or (like_delta or 0) < 0:
            momentum_score -= 2.0
        if previous.selected_rank and previous.selected_rank <= 100 and abs(momentum_score) < 1.0:
            momentum_score += 1.5  # stable previously-selected products stay visible

    final_score = max(0.0, base_score + momentum_score)
    breakdown = ScoreBreakdown(
        purchase_score=round(purchase_score, 4),
        like_score=round(like_score, 4),
        review_score=round(review_score, 4),
        rating_score=round(rating_score, 4),
        search_rank_score=round(search_rank_score, 4),
        price_sanity_score=round(price_sanity_score, 4),
        momentum_score=round(momentum_score, 4),
        final_score=round(final_score, 4),
    )
    return ScoredNaverProduct(
        candidate=candidate,
        base_score=base_score,
        momentum_score=momentum_score,
        final_score=final_score,
        breakdown=breakdown,
        previous_score=previous_score,
        score_delta=score_delta,
        previous_search_rank=previous_search_rank,
        search_rank_delta=search_rank_delta,
        purchase_delta=purchase_delta,
        like_delta=like_delta,
        review_delta=review_delta,
    )


def _delta(current: Optional[int], previous: Optional[int]) -> Optional[int]:
    if current is None or previous is None:
        return None
    return current - previous


def _positive_delta_score(delta: Optional[int], *, cap: int, weight: float) -> float:
    if delta is None:
        return 0.0
    if delta <= 0:
        return max(delta / cap * weight, -weight)
    return min(delta / cap, 1.0) * weight


class NaverKeywordMiner:
    """Agent that turns a keyword into a scored top-100 candidate list."""

    def __init__(
        self,
        *,
        db: Any = None,
        scraper: Optional[NaverShoppingScraper] = None,
        owns_scraper: Optional[bool] = None,
        history_days: int = 7,
    ) -> None:
        self.db = db if db is not None else get_db()
        self.scraper = scraper
        self.owns_scraper = (scraper is None) if owns_scraper is None else owns_scraper
        self.history_days = history_days

    def run_keyword(
        self,
        keyword: str,
        *,
        candidate_limit: int = 350,
        top_n: int = 100,
        detail_limit: Optional[int] = None,
        persist: bool = True,
    ) -> NaverKeywordRunResult:
        started = datetime.now(timezone.utc)
        normalized = normalize_keyword(keyword)
        # Detail pool: илүү олон бараа нээж шүүж, дараа нь top_n-ийг social-оор сонгоно.
        # NAVER_DETAIL_POOL (default 350) эсвэл NAVER_DETAIL_LIMIT.
        detail_limit = _effective_detail_limit(candidate_limit, detail_limit)
        run_id = self._create_run(keyword, normalized, candidate_limit, top_n) if persist else None

        result = NaverKeywordRunResult(
            keyword=keyword,
            started_at=started,
            finished_at=started,
            candidates_found=0,
            details_scraped=0,
            run_id=run_id,
        )

        if self.scraper is None:
            self.scraper = NaverShoppingScraper()
            self.scraper.start()

        try:
            candidates = self.scraper.search_products(  # type: ignore[union-attr]
                keyword,
                max_candidates=candidate_limit,
            )
            result.candidates_found = len(candidates)
            logger.info("Naver keyword={!r}: {} candidates", keyword, len(candidates))

            enriched: list[NaverProductCandidate] = []
            for candidate in candidates[:detail_limit]:
                try:
                    enriched.append(self.scraper.enrich_detail(candidate))  # type: ignore[union-attr]
                    result.details_scraped += 1
                except Exception as exc:  # noqa: BLE001
                    result.errors.append(f"detail rank={candidate.search_rank}: {exc}")
                    logger.warning("Detail scrape failed rank={} {}", candidate.search_rank, exc)
                    enriched.append(candidate)

            # If detail_limit is lower than candidate_limit, still score the rest with list-page signals.
            enriched.extend(candidates[detail_limit:])

            previous = self._load_previous_signals(normalized, [c.url for c in enriched])
            zsr = _env_bool("NAVER_ZERO_SEARCH_RANK_WHEN_SOCIAL", True)
            scored = [
                score_candidate(
                    c,
                    previous=previous.get(c.url),
                    max_rank=max(candidate_limit, len(enriched), 1),
                    zero_search_rank_when_social=zsr,
                )
                for c in enriched
            ]
            if _env_bool("NAVER_REQUIRE_DETAIL_SIGNALS", False):
                with_signals = [p for p in scored if _has_social_signals(p.candidate)]
                if len(with_signals) >= top_n:
                    scored = with_signals
                elif with_signals:
                    logger.warning(
                        "NAVER_REQUIRE_DETAIL_SIGNALS: only {} / {} have purchase/like; "
                        "filling remainder from full list.",
                        len(with_signals),
                        top_n,
                    )
            scored.sort(
                key=lambda p: (
                    p.final_score,
                    p.candidate.purchase_count or 0,
                    p.candidate.like_count or 0,
                    -(p.candidate.search_rank or 0),
                ),
                reverse=True,
            )
            selected = scored[:top_n]
            for rank, item in enumerate(selected, 1):
                item.selected_rank = rank
            result.selected = selected

            if persist and run_id is not None:
                selected_urls = {p.candidate.url: p.selected_rank for p in selected}
                self._insert_signals(run_id, normalized, scored, selected_urls)
                self._finish_run(run_id, "Completed", None)

        except Exception as exc:  # noqa: BLE001
            logger.exception("NaverKeywordMiner failed for {!r}", keyword)
            result.errors.append(str(exc))
            if persist and run_id is not None:
                self._finish_run(run_id, "Failed", str(exc)[:1000])
        finally:
            if self.owns_scraper and self.scraper is not None:
                self.scraper.close()
            result.finished_at = datetime.now(timezone.utc)
            logger.info(result.summary())
            with _ignore_db_errors():
                self.db.log("INFO" if not result.errors else "ERROR", result.summary(), source=SOURCE_NAME)

        return result

    def _create_run(self, keyword: str, normalized: str, candidate_limit: int, top_n: int) -> int:
        sql = """
            INSERT INTO NaverKeywordRuns
                (Keyword, NormalizedKeyword, Source, CandidateLimit, SelectedLimit, Status)
            OUTPUT INSERTED.RunID
            VALUES (?, ?, 'Manual', ?, ?, 'Running');
        """
        with self.db.cursor() as cur:
            cur.execute(sql, (keyword, normalized, candidate_limit, top_n))
            row = cur.fetchone()
            return int(row[0])

    def _finish_run(self, run_id: int, status: str, error: Optional[str]) -> None:
        self.db.execute(
            """
            UPDATE NaverKeywordRuns
               SET FinishedAt = SYSUTCDATETIME(),
                   Status = ?,
                   ErrorMessage = ?
             WHERE RunID = ?
            """,
            (status, error, run_id),
        )

    def _load_previous_signals(
        self,
        normalized_keyword: str,
        urls: Sequence[str],
    ) -> dict[str, PreviousNaverSignal]:
        if not urls:
            return {}
        out: dict[str, PreviousNaverSignal] = {}
        unique_urls = list(dict.fromkeys(urls))
        for chunk in _chunks(unique_urls, 400):
            placeholders = ",".join("?" for _ in chunk)
            try:
                rows = self.db.query_dict(
                    f"""
                    WITH ranked AS (
                        SELECT ProductURL, SearchRank, SelectedRank,
                               PurchaseCount, LikeCount, ReviewCount, FinalScore,
                               ROW_NUMBER() OVER (
                                   PARTITION BY ProductURL
                                   ORDER BY CreatedAt DESC
                               ) AS rn
                          FROM NaverProductSignals
                         WHERE NormalizedKeyword = ?
                           AND CreatedAt >= DATEADD(DAY, -?, SYSUTCDATETIME())
                           AND ProductURL IN ({placeholders})
                    )
                    SELECT *
                      FROM ranked
                     WHERE rn = 1
                    """,
                    (normalized_keyword, self.history_days, *chunk),
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Previous Naver signal history unavailable: {}", exc)
                return {}
            for r in rows:
                out[r["ProductURL"]] = PreviousNaverSignal(
                    product_url=r["ProductURL"],
                    search_rank=_as_int(r.get("SearchRank")),
                    selected_rank=_as_int(r.get("SelectedRank")),
                    purchase_count=_as_int(r.get("PurchaseCount")),
                    like_count=_as_int(r.get("LikeCount")),
                    review_count=_as_int(r.get("ReviewCount")),
                    final_score=_as_float(r.get("FinalScore")),
                )
        return out

    def _insert_signals(
        self,
        run_id: int,
        normalized_keyword: str,
        scored: Sequence[ScoredNaverProduct],
        selected_urls: dict[str, Optional[int]],
    ) -> None:
        sql = """
            INSERT INTO NaverProductSignals
                (RunID, Keyword, NormalizedKeyword, ProductURL, NaverProductID,
                 SearchRank, SelectedRank, IsSelected, ProductName, MallName,
                 Price, ImageURL, DeliveryText, PurchaseCount, LikeCount,
                 ReviewCount, ReviewRating, BaseScore, MomentumScore, FinalScore,
                 PreviousScore, ScoreDelta, PreviousSearchRank, SearchRankDelta,
                 PurchaseDelta, LikeDelta, ReviewDelta, ScoreBreakdown,
                 DetailScrapedAt, RawText, RawData)
            VALUES
                (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                 ?, ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME(), ?, ?);
        """
        params = []
        for item in scored:
            c = item.candidate
            selected_rank = selected_urls.get(c.url)
            params.append((
                run_id,
                c.keyword,
                normalized_keyword,
                c.url,
                c.naver_product_id,
                c.search_rank,
                selected_rank,
                1 if selected_rank else 0,
                c.title,
                c.mall_name,
                c.price,
                c.image_url,
                c.delivery_text,
                c.purchase_count,
                c.like_count,
                c.review_count,
                c.review_rating,
                item.base_score,
                item.momentum_score,
                item.final_score,
                item.previous_score,
                item.score_delta,
                item.previous_search_rank,
                item.search_rank_delta,
                item.purchase_delta,
                item.like_delta,
                item.review_delta,
                item.breakdown.as_json(),
                c.raw_text,
                json.dumps(c.raw_data, ensure_ascii=False) if c.raw_data else None,
            ))
        with self.db.cursor() as cur:
            cur.fast_executemany = True
            cur.executemany(sql, params)


def render_markdown(result: NaverKeywordRunResult) -> str:
    lines = [
        f"# Naver Keyword Top Products - {result.keyword}",
        "",
        result.summary(),
        "",
        "| Rank | Score | Momentum | Search | Product | Purchase | Like | Review | Price | URL |",
        "|---:|---:|---:|---:|---|---:|---:|---:|---:|---|",
    ]
    for item in result.selected:
        c = item.candidate
        title = (c.title or "")[:60].replace("|", "/")
        lines.append(
            f"| {item.selected_rank} | {item.final_score:.1f} | {item.momentum_score:+.1f} "
            f"| {c.search_rank} | {title} | {c.purchase_count or 0} "
            f"| {c.like_count or 0} | {c.review_count or 0} "
            f"| {c.price or 0} | {c.url} |"
        )
    if result.errors:
        lines.extend(["", "## Errors"])
        lines.extend(f"- {e}" for e in result.errors[:20])
    return "\n".join(lines)


def _chunks(items: Sequence[str], size: int):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _as_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class _ignore_db_errors:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc is not None:
            logger.debug("DB log skipped: {}", exc)
        return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()
    parser = argparse.ArgumentParser(description="Mine Naver Shopping top products for one keyword")
    parser.add_argument("keyword", help="Naver keyword to mine")
    parser.add_argument("--candidate-limit", type=int, default=350)
    parser.add_argument("--top", type=int, default=100)
    parser.add_argument("--detail-limit", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Do not write DB rows")
    parser.add_argument("--out", type=str, default=None, help="Write markdown report")
    args = parser.parse_args()

    agent = NaverKeywordMiner()
    result = agent.run_keyword(
        args.keyword,
        candidate_limit=args.candidate_limit,
        top_n=args.top,
        detail_limit=args.detail_limit,
        persist=not args.dry_run,
    )
    md = render_markdown(result)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"[OK] report written: {args.out}")
    else:
        print(md)
    return 1 if result.errors else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
