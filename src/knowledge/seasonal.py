"""seasonal.py — Season-based keyword filter for product trend detection.

Зорилго:
    Ably/SmartStore top 100-аас чиний бизнест хамааралгүй **гадуур улирлын**
    бүтээгдэхүүнүүдийг (жишээ: зун ирсэн боловч 니트/후드/패딩) хасаж,
    улирлын **зорилтот** бүтээгдэхүүнүүдийг (반팔/린넨/원피스) highlight хийнэ.

Design:
    - Keywords-ийг `SeasonalKeywords` хүснэгтэд хадгалдаг (2 polarity: Include/Exclude)
    - `ProductSeasonalTags` нь product × keyword match-ыг хадгалдаг (audit trail)
    - In-memory cache нь scan бүрд re-query хийхгүй байхын тулд (60 sec TTL)
    - Pure functions + DB-backed — unit test-д фэйк cursor хангалттай

Usage:
    from src.knowledge.seasonal import SeasonalFilter, get_current_season

    season = get_current_season()  # 'Summer' at 2026-05
    sf = SeasonalFilter(season=season)

    for product in products:
        tags = sf.tag(product.url, product.title)
        if sf.is_out_of_season(product.title):
            logger.info(f"Skipping {product.title[:40]} — off-season")
            continue

        # Or highlight in-season items:
        if sf.is_in_season(product.title):
            product.seasonal_highlight = True
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Iterable, Optional, Protocol, Sequence

from loguru import logger


# =============================================================================
# Types
# =============================================================================
class Polarity(str, Enum):
    INCLUDE = "Include"
    EXCLUDE = "Exclude"


class Season(str, Enum):
    SPRING = "Spring"
    SUMMER = "Summer"
    FALL = "Fall"
    WINTER = "Winter"
    ALL = "All"


@dataclass(frozen=True, slots=True)
class Keyword:
    """Нэгж seasonal keyword (DB row-тэй 1:1)."""
    keyword_id: int
    text: str
    normalized: str
    season: str
    polarity: str           # 'Include' | 'Exclude'
    priority: int           # 1=primary, 2=secondary, 3=hint
    category: Optional[str] = None


@dataclass(slots=True)
class SeasonalTag:
    """Нэг product-д үүсгэсэн match record."""
    keyword_id: int
    keyword: str
    season: str
    polarity: str
    priority: int
    matched_text: str       # what substring matched (first occurrence)
    category: Optional[str] = None


@dataclass(slots=True)
class SeasonalVerdict:
    """Product-ийн нэгтгэсэн seasonal үнэлгээ."""
    product_url: str
    product_text: str
    season: str             # evaluated against this season
    include_tags: list[SeasonalTag] = field(default_factory=list)
    exclude_tags: list[SeasonalTag] = field(default_factory=list)

    @property
    def is_in_season(self) -> bool:
        """True бол summer-т найзалсан хувцас."""
        return bool(self.include_tags)

    @property
    def is_out_of_season(self) -> bool:
        """True бол summer-т таарахгүй (winter/cold) хувцас."""
        return bool(self.exclude_tags)

    @property
    def is_ambiguous(self) -> bool:
        """Both polarities — handle carefully (e.g. '썸머 니트')."""
        return self.is_in_season and self.is_out_of_season

    @property
    def effective_polarity(self) -> Optional[str]:
        """
        Decision rule:
        - Include priority 1 болон exclude priority 1 хоёулаа бол None (ambiguous)
        - Include priority < Exclude priority → Include
        - Exclude priority < Include priority → Exclude
        - Хоёулаа ижил → Exclude (safety-first — гэнэтийн winter-item заналаас аврах)
        """
        if not self.include_tags and not self.exclude_tags:
            return None
        if not self.exclude_tags:
            return "Include"
        if not self.include_tags:
            return "Exclude"

        min_inc = min(t.priority for t in self.include_tags)
        min_exc = min(t.priority for t in self.exclude_tags)
        if min_inc < min_exc:
            return "Include"
        if min_exc < min_inc:
            return "Exclude"
        return "Exclude"

    def as_dict(self) -> dict:
        return {
            "url": self.product_url,
            "season": self.season,
            "verdict": self.effective_polarity,
            "include": [t.keyword for t in self.include_tags],
            "exclude": [t.keyword for t in self.exclude_tags],
        }


# =============================================================================
# DB source protocol (for testability)
# =============================================================================
class KeywordSource(Protocol):
    """Keyword-ийн эх үүсвэр (DB эсвэл fake)."""

    def list_keywords(self, season: str) -> list[Keyword]: ...

    def persist_tags(
        self,
        product_url: str,
        product_id: Optional[int],
        tags: Sequence[SeasonalTag],
    ) -> int: ...


class DBKeywordSource:
    """Production keyword source — wraps `src.db.get_db()`."""

    def __init__(self, db=None):
        from src.db import get_db  # noqa — lazy for testability
        self._db = db or get_db()

    def list_keywords(self, season: str) -> list[Keyword]:
        rows = self._db.fetch_all(
            """
            SELECT KeywordID, Keyword, NormalizedKeyword, Season, Polarity,
                   Priority, Category
              FROM SeasonalKeywords
             WHERE IsActive = 1
               AND (Season = ? OR Season = 'All')
            """,
            (season,),
        )
        return [
            Keyword(
                keyword_id=int(r[0]),
                text=r[1],
                normalized=r[2],
                season=r[3],
                polarity=r[4],
                priority=int(r[5]) if r[5] is not None else 2,
                category=r[6],
            )
            for r in rows
        ]

    def persist_tags(
        self,
        product_url: str,
        product_id: Optional[int],
        tags: Sequence[SeasonalTag],
    ) -> int:
        if not tags:
            return 0
        count = 0
        for t in tags:
            try:
                self._db.execute(
                    """
                    MERGE INTO ProductSeasonalTags AS tgt
                    USING (SELECT ? AS ProductURL, ? AS KeywordID) AS src
                       ON tgt.ProductURL = src.ProductURL
                      AND tgt.KeywordID = src.KeywordID
                    WHEN MATCHED THEN
                        UPDATE SET MatchedText = ?, TaggedAt = SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN
                        INSERT (ProductURL, ProductID, KeywordID, Season, Polarity, MatchedText)
                        VALUES (src.ProductURL, ?, src.KeywordID, ?, ?, ?);
                    """,
                    (
                        product_url, t.keyword_id,
                        t.matched_text,
                        product_id, t.season, t.polarity, t.matched_text,
                    ),
                )
                count += 1
            except Exception as e:  # noqa — DB error shouldn't crash scan
                logger.warning(
                    "Failed to persist seasonal tag url={} kw={}: {}",
                    product_url[:60], t.keyword, e
                )
        return count


# =============================================================================
# Main filter class
# =============================================================================
class SeasonalFilter:
    """Нэг season-оор тогтоосон filter instance.

    Threadsafe, in-memory keyword cache-тай (60 sec TTL by default).
    """

    _CACHE_TTL = 60.0  # seconds

    def __init__(
        self,
        season: Optional[str] = None,
        *,
        source: Optional[KeywordSource] = None,
    ):
        self.season = season or get_current_season()
        self._source = source or DBKeywordSource()
        self._cache: list[Keyword] | None = None
        self._cache_ts: float = 0.0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Keyword access
    # ------------------------------------------------------------------ #
    def keywords(self, *, refresh: bool = False) -> list[Keyword]:
        """Load keywords for the current season (cached)."""
        with self._lock:
            fresh = self._cache is not None and (time.time() - self._cache_ts) < self._CACHE_TTL
            if refresh or not fresh:
                self._cache = self._source.list_keywords(self.season)
                self._cache_ts = time.time()
                logger.debug(
                    "SeasonalFilter cache loaded: {} keywords for season {}",
                    len(self._cache), self.season,
                )
            return list(self._cache)

    def _keywords_by_polarity(self, polarity: str) -> list[Keyword]:
        return [k for k in self.keywords() if k.polarity == polarity]

    # ------------------------------------------------------------------ #
    # Matching
    # ------------------------------------------------------------------ #
    def tag(self, product_text: str) -> list[SeasonalTag]:
        """Нэг product-ийн text-ийг бүх keyword-той харьцуулж match-уудыг буцаана."""
        if not product_text:
            return []

        normalized = normalize(product_text)
        matches: list[SeasonalTag] = []
        for kw in self.keywords():
            if kw.normalized in normalized:
                matches.append(SeasonalTag(
                    keyword_id=kw.keyword_id,
                    keyword=kw.text,
                    season=kw.season,
                    polarity=kw.polarity,
                    priority=kw.priority,
                    matched_text=kw.normalized,
                    category=kw.category,
                ))
        return matches

    def evaluate(self, product_url: str, product_text: str) -> SeasonalVerdict:
        """Full verdict for a single product."""
        tags = self.tag(product_text)
        verdict = SeasonalVerdict(
            product_url=product_url,
            product_text=product_text,
            season=self.season,
            include_tags=[t for t in tags if t.polarity == "Include"],
            exclude_tags=[t for t in tags if t.polarity == "Exclude"],
        )
        return verdict

    # ------------------------------------------------------------------ #
    # Convenience
    # ------------------------------------------------------------------ #
    def is_in_season(self, product_text: str) -> bool:
        return self.evaluate("", product_text).is_in_season

    def is_out_of_season(self, product_text: str) -> bool:
        return self.evaluate("", product_text).is_out_of_season

    def filter_products(
        self,
        products: Iterable[tuple[str, str]],       # [(url, text), ...]
        *,
        drop_exclude: bool = True,
        require_include: bool = False,
    ) -> tuple[list[SeasonalVerdict], list[SeasonalVerdict]]:
        """
        Returns (kept, dropped) verdicts.

        Parameters:
            drop_exclude: True бол exclude matched product-г дроп хийнэ
            require_include: True бол зөвхөн include-tагtai products-ыг хадгална
        """
        kept: list[SeasonalVerdict] = []
        dropped: list[SeasonalVerdict] = []
        for url, text in products:
            v = self.evaluate(url, text)
            if drop_exclude and v.effective_polarity == "Exclude":
                dropped.append(v)
                continue
            if require_include and not v.is_in_season:
                dropped.append(v)
                continue
            kept.append(v)
        return kept, dropped

    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #
    def persist(
        self,
        product_url: str,
        product_id: Optional[int],
        tags: Sequence[SeasonalTag],
    ) -> int:
        """Save tags to DB. Returns # rows written."""
        return self._source.persist_tags(product_url, product_id, tags)


# =============================================================================
# Season inference (Korea market — UTC+9)
# =============================================================================
def get_current_season(now: Optional[datetime] = None) -> str:
    """Commercial season for Korea fashion market.

    Retail calendar (not solar) — S/S launches in Mar-Apr, peaks May-Jul;
    F/W launches in Aug-Sep, peaks Oct-Jan. Seller perspective.

    Boundaries:
      - Spring:  3, 4          (S/S early launches)
      - Summer:  5, 6, 7, 8    (S/S peak incl. early May launches)
      - Fall:    9, 10         (F/W early)
      - Winter:  11, 12, 1, 2  (F/W peak)

    Override: set `SEASON_OVERRIDE` env var to force any value
    (e.g. for testing or intentional targeting).
    """
    import os as _os  # local to avoid top-level cycles
    override = _os.getenv("SEASON_OVERRIDE", "").strip()
    if override:
        return override

    now = now or datetime.now()
    m = now.month
    if 3 <= m <= 4:
        return Season.SPRING.value
    if 5 <= m <= 8:
        return Season.SUMMER.value
    if 9 <= m <= 10:
        return Season.FALL.value
    return Season.WINTER.value


# =============================================================================
# Normalization helpers
# =============================================================================
_WHITESPACE_RE = re.compile(r"\s+")
_BRACKET_RE = re.compile(r"[\(\[\{].*?[\)\]\}]")


def normalize(text: str) -> str:
    """Normalize product text for keyword matching.

    - Lowercase ASCII portion
    - Collapse whitespace
    - Leave Korean Hangul unchanged (they don't have case)
    - Optionally strip bracketed content (e.g., '[기획]', '(4color)')
    """
    if not text:
        return ""
    t = text.lower()
    t = _WHITESPACE_RE.sub(" ", t)
    return t.strip()


def normalize_keyword(text: str) -> str:
    """Same as normalize but with stricter punctuation stripping."""
    t = normalize(text)
    return t.replace(" ", "")
