"""
db_manager.py — MSSQL холболт ба CRUD үйлдлүүдийн төв модуль.

Энэхүү модуль нь `DATABASE_SCHEMA.sql`-д тодорхойлсон 3 хүснэгтэд
(Products, ProductContent, SystemLogs) зориулсан өндөр түвшний API өгнө.

Хэрэглээний жишээ:
    from src.db import get_db

    db = get_db()
    pid = db.insert_product(
        source_url="https://m.a-bly.com/goods/12345",
        ably_price=39000,
    )
    db.log("INFO", f"Шинэ бараа бүртгэв: {pid}")
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Iterator, Optional, Sequence

import pyodbc
from dotenv import load_dotenv
from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

load_dotenv()


# ---------------------------------------------------------------------------
# Data Transfer Objects
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class ProductRow:
    """`Products` хүснэгтийн нэг мөрийг төлөөлөх DTO."""

    product_id: int
    source_url: str
    sinsang_url: Optional[str]
    ably_price: Optional[int]
    sinsang_price: Optional[int]
    profit_margin: Optional[float]
    status: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]


@dataclass(slots=True)
class ProductContentRow:
    content_id: int
    product_id: int
    original_title: Optional[str]
    ai_generated_title: Optional[str]
    ai_generated_desc: Optional[str]
    keywords: Optional[str]


@dataclass(slots=True)
class RankingSnapshotRow:
    """`RankingSnapshots` хүснэгтийн нэг мөрийг төлөөлөх DTO."""

    snapshot_id: int
    snapshot_at: datetime
    platform: str
    category: Optional[str]
    position: int
    product_url: str
    product_name: Optional[str]
    price: Optional[int]
    seller_name: Optional[str]
    image_url: Optional[str]


@dataclass(slots=True)
class RankingSnapshotInput:
    """Шинээр RankingSnapshots-д бичих өгөгдөл."""

    platform: str
    position: int
    product_url: str
    category: Optional[str] = None
    product_name: Optional[str] = None
    price: Optional[int] = None
    seller_name: Optional[str] = None
    image_url: Optional[str] = None
    raw_data: Optional[str] = None


@dataclass(slots=True)
class KeywordRow:
    """`Keywords` хүснэгтийн нэг мөрийг төлөөлөх DTO."""

    keyword_id: int
    brand_id: Optional[int]
    term: str
    normalized_term: str
    source: str
    is_active: bool
    last_scan_at: Optional[datetime]


@dataclass(slots=True)
class KeywordSearchResultInput:
    """Шинээр `KeywordSearchResults`-д бичих өгөгдөл."""

    keyword_id: int
    rank: int
    product_url: str
    score: float
    brand_id: Optional[int] = None
    platform: str = "ably"
    search_rank_original: Optional[int] = None
    search_rank_in_window: Optional[int] = None
    product_sno: Optional[int] = None
    product_name: Optional[str] = None
    price: Optional[int] = None
    discount_rate: Optional[int] = None
    likes: Optional[int] = None
    buying_now: Optional[int] = None
    review_count: Optional[int] = None
    view_count: Optional[int] = None
    sell_count: Optional[int] = None
    market_favorites: Optional[int] = None
    market_satisfaction: Optional[float] = None
    market_sno: Optional[int] = None
    market_name: Optional[str] = None
    raw_signals: Optional[str] = None     # JSON string


# ---------------------------------------------------------------------------
# Connection / Manager
# ---------------------------------------------------------------------------
# `pyodbc`-ийн уг алдаанууд нь түр зуурын сүлжээний асуудалтай холбоотой
# тул retry-р сэргээж болох ангилал.
_TRANSIENT_ERRORS: tuple[type[Exception], ...] = (
    pyodbc.OperationalError,
    pyodbc.InterfaceError,
)


class DBManager:
    """MSSQL дээр тулгуурласан thread-safe мэдээллийн сангийн менежер.

    * `pyodbc`-ийн нэг л холболтыг lazy-аар нээж, lock-ийн дор ашигладаг.
    * `cursor()` context manager нь автомат commit/rollback хийнэ.
    * Бүх write үйлдэл `tenacity`-р дамжин богино хугацааны гэмтлийг
      экспоненциал backoff-оор дахин оролдоно.
    """

    _instance: "DBManager | None" = None
    _instance_lock = threading.Lock()

    def __init__(self, connection_string: Optional[str] = None) -> None:
        self.connection_string = connection_string or os.getenv("MSSQL_CONNECTION_STRING")
        if not self.connection_string:
            raise RuntimeError(
                "MSSQL_CONNECTION_STRING тохируулагдаагүй байна. "
                ".env файлаа шалгана уу."
            )

        self._conn: Optional[pyodbc.Connection] = None
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ #
    # Singleton helper
    # ------------------------------------------------------------------ #
    @classmethod
    def instance(cls) -> "DBManager":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    # ------------------------------------------------------------------ #
    # Connection lifecycle
    # ------------------------------------------------------------------ #
    def connect(self) -> pyodbc.Connection:
        """Холболт байхгүй бол шинээр нээнэ."""
        with self._lock:
            if self._conn is None:
                logger.debug("MSSQL холболт нээж байна...")
                self._conn = pyodbc.connect(self.connection_string, autocommit=False)
                logger.info("MSSQL-д амжилттай холбогдлоо.")
            return self._conn

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                finally:
                    self._conn = None
                logger.info("MSSQL холболт хаагдлаа.")

    def __enter__(self) -> "DBManager":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------------ #
    # Cursor context manager
    # ------------------------------------------------------------------ #
    @contextmanager
    def cursor(self, *, commit: bool = True) -> Iterator[pyodbc.Cursor]:
        """`with db.cursor() as cur:` хэлбэрээр ашиглана.

        * Алдаа гарвал автоматаар rollback.
        * `commit=False` гэж дамжуулбал зөвхөн query (SELECT) горимд хэрэглэнэ.
        """
        conn = self.connect()
        with self._lock:
            cur = conn.cursor()
            try:
                yield cur
                if commit:
                    conn.commit()
            except Exception:
                conn.rollback()
                logger.exception("DB үйлдэл алдаа гарч rollback хийлээ.")
                raise
            finally:
                cur.close()

    # ------------------------------------------------------------------ #
    # Generic helpers
    # ------------------------------------------------------------------ #
    @retry(
        retry=retry_if_exception_type(_TRANSIENT_ERRORS),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        """INSERT / UPDATE / DELETE гүйцэтгэж нөлөөлсөн мөрийн тоог буцаана."""
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount

    @retry(
        retry=retry_if_exception_type(_TRANSIENT_ERRORS),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[pyodbc.Row]:
        with self.cursor(commit=False) as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> Optional[pyodbc.Row]:
        with self.cursor(commit=False) as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    # ------------------------------------------------------------------ #
    # Schema bootstrap
    # ------------------------------------------------------------------ #
    def ensure_schema(self, schema_path: str | os.PathLike[str]) -> None:
        """`DATABASE_SCHEMA.sql` файлыг уншиж, хүснэгт үүсгээгүй бол үүсгэнэ."""
        with open(schema_path, "r", encoding="utf-8") as f:
            raw_sql = f.read()

        # MSSQL нь `GO` тусгаарлагч хэрэглэдэг, харин pyodbc дэмждэггүй.
        statements = [
            stmt.strip()
            for stmt in raw_sql.replace("\r\n", "\n").split(";")
            if stmt.strip() and not stmt.strip().startswith("--")
        ]
        with self.cursor() as cur:
            for stmt in statements:
                # Хүснэгт байгаа эсэхийг шалгах wrapper нэмж өгнө.
                first_token = stmt.split()[0].upper()
                if first_token == "CREATE":
                    table_name = self._extract_table_name(stmt)
                    if table_name and self._table_exists(cur, table_name):
                        logger.debug(f"`{table_name}` хүснэгт аль хэдийн үүссэн, алгасав.")
                        continue
                cur.execute(stmt)
        logger.info("DB схем шалгагдаж бэлэн боллоо.")

    @staticmethod
    def _extract_table_name(create_sql: str) -> Optional[str]:
        tokens = create_sql.split()
        for i, tok in enumerate(tokens):
            if tok.upper() == "TABLE" and i + 1 < len(tokens):
                return tokens[i + 1].strip("[]")
        return None

    @staticmethod
    def _table_exists(cur: pyodbc.Cursor, table_name: str) -> bool:
        cur.execute(
            "SELECT 1 FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = ?",
            table_name,
        )
        return cur.fetchone() is not None

    # ================================================================== #
    # Products
    # ================================================================== #
    def insert_product(
        self,
        *,
        source_url: str,
        source_platform: str = "ably",
        ably_price: Optional[int] = None,
        sinsang_url: Optional[str] = None,
        sinsang_price: Optional[int] = None,
        profit_margin: Optional[float] = None,
        status: str = "Spotted",
        current_stage: int = 1,
        product_name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> int:
        """Шинэ бараа нэмэх ба `ProductID`-г буцаана."""
        sql = """
            INSERT INTO Products
                (SourceURL, SourcePlatform, ProductName, Description, SinsangURL,
                 AblyPrice, SinsangPrice, ProfitMargin, Status, CurrentStage, UpdatedAt)
            OUTPUT INSERTED.ProductID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME());
        """
        params = (source_url, source_platform, product_name, description,
                  sinsang_url, ably_price, sinsang_price, profit_margin,
                  status, current_stage)
        with self.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return int(row[0])

    def upsert_product_by_url(
        self,
        *,
        source_url: str,
        source_platform: str = "ably",
        ably_price: Optional[int] = None,
        status: str = "Spotted",
        product_name: Optional[str] = None,
    ) -> tuple[int, bool]:
        """Бараа URL-ээр давхардлыг шалгаж нэмэх/шинэчлэх (idempotent).

        Returns:
            (product_id, is_new) — `is_new=True` бол шинээр insert хийсэн.
        """
        existing = self.fetch_one(
            "SELECT ProductID FROM Products WHERE SourceURL = ?",
            (source_url,),
        )
        if existing:
            pid = int(existing[0])
            self.execute(
                """
                UPDATE Products
                   SET AblyPrice   = COALESCE(?, AblyPrice),
                       ProductName = COALESCE(?, ProductName),
                       Status      = CASE WHEN Status = 'Ignored' THEN Status ELSE ? END,
                       UpdatedAt   = SYSUTCDATETIME()
                 WHERE ProductID = ?
                """,
                (ably_price, product_name, status, pid),
            )
            return pid, False
        pid = self.insert_product(
            source_url=source_url,
            source_platform=source_platform,
            ably_price=ably_price,
            status=status,
            product_name=product_name,
        )
        return pid, True

    def product_exists(self, source_url: str) -> bool:
        return self.fetch_one(
            "SELECT 1 FROM Products WHERE SourceURL = ?", (source_url,)
        ) is not None

    def update_product_status(
        self,
        product_id: int,
        status: str,
        *,
        reason: Optional[str] = None,
    ) -> None:
        if reason is None:
            self.execute(
                "UPDATE Products SET Status = ?, UpdatedAt = GETDATE() WHERE ProductID = ?",
                (status, product_id),
            )
        else:
            self.execute(
                "UPDATE Products SET Status = ?, StatusReason = ?, "
                "UpdatedAt = GETDATE() WHERE ProductID = ?",
                (status, reason[:500], product_id),
            )

    def query_dict(self, sql: str, params: Sequence[Any] = ()) -> list[dict]:
        """SQL-ээс dictionary list буцаана (column name -> value)."""
        with self.cursor(commit=False) as cur:
            cur.execute(sql, params)
            columns = [col[0] for col in cur.description] if cur.description else []
            rows = cur.fetchall()
            return [dict(zip(columns, row)) for row in rows]

    def update_product_match(
        self,
        product_id: int,
        *,
        sinsang_url: str,
        sinsang_price: int,
        profit_margin: float,
        status: str = "Matched",
    ) -> None:
        self.execute(
            """
            UPDATE Products
               SET SinsangURL    = ?,
                   SinsangPrice  = ?,
                   ProfitMargin  = ?,
                   Status        = ?,
                   UpdatedAt     = GETDATE()
             WHERE ProductID     = ?
            """,
            (sinsang_url, sinsang_price, profit_margin, status, product_id),
        )

    def get_product(self, product_id: int) -> Optional[ProductRow]:
        row = self.fetch_one(
            "SELECT * FROM Products WHERE ProductID = ?",
            (product_id,),
        )
        return self._row_to_product(row) if row else None

    def list_products_by_status(self, status: str, limit: int = 100) -> list[ProductRow]:
        rows = self.fetch_all(
            f"SELECT TOP (?) * FROM Products WHERE Status = ? ORDER BY CreatedAt DESC",
            (limit, status),
        )
        return [self._row_to_product(r) for r in rows]

    @staticmethod
    def _row_to_product(row: pyodbc.Row) -> ProductRow:
        return ProductRow(
            product_id=row.ProductID,
            source_url=row.SourceURL,
            sinsang_url=row.SinsangURL,
            ably_price=row.AblyPrice,
            sinsang_price=row.SinsangPrice,
            profit_margin=float(row.ProfitMargin) if row.ProfitMargin is not None else None,
            status=row.Status,
            created_at=row.CreatedAt,
            updated_at=row.UpdatedAt,
        )

    # ================================================================== #
    # RankingSnapshots
    # ================================================================== #
    def insert_snapshot(self, snapshot: RankingSnapshotInput) -> int:
        """Нэг snapshot мөр оруулж SnapshotID-г буцаана."""
        sql = """
            INSERT INTO RankingSnapshots
                (Platform, Category, Position, ProductURL, ProductName,
                 Price, SellerName, ImageURL, RawData)
            OUTPUT INSERTED.SnapshotID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (
            snapshot.platform,
            snapshot.category,
            snapshot.position,
            snapshot.product_url,
            snapshot.product_name,
            snapshot.price,
            snapshot.seller_name,
            snapshot.image_url,
            snapshot.raw_data,
        )
        with self.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return int(row[0])

    def insert_snapshots_batch(
        self, snapshots: Sequence[RankingSnapshotInput]
    ) -> int:
        """Batch insert (нэг transaction-д). Нэмэгдсэн мөрийн тоог буцаана."""
        if not snapshots:
            return 0
        sql = """
            INSERT INTO RankingSnapshots
                (Platform, Category, Position, ProductURL, ProductName,
                 Price, SellerName, ImageURL, RawData)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = [
            (
                s.platform, s.category, s.position, s.product_url,
                s.product_name, s.price, s.seller_name, s.image_url, s.raw_data,
            )
            for s in snapshots
        ]
        with self.cursor() as cur:
            cur.fast_executemany = True
            cur.executemany(sql, params)
        return len(snapshots)

    def latest_snapshot(
        self, product_url: str, *, platform: str = "ably"
    ) -> Optional[RankingSnapshotRow]:
        """Бараагийн хамгийн сүүлийн snapshot-ыг буцаана."""
        row = self.fetch_one(
            """
            SELECT TOP 1 *
              FROM RankingSnapshots
             WHERE ProductURL = ? AND Platform = ?
             ORDER BY SnapshotAt DESC
            """,
            (product_url, platform),
        )
        return self._row_to_snapshot(row) if row else None

    def snapshots_in_window(
        self, product_url: str, *, hours: int = 24, platform: str = "ably"
    ) -> list[RankingSnapshotRow]:
        rows = self.fetch_all(
            """
            SELECT *
              FROM RankingSnapshots
             WHERE ProductURL = ?
               AND Platform   = ?
               AND SnapshotAt >= DATEADD(hour, -?, SYSUTCDATETIME())
             ORDER BY SnapshotAt DESC
            """,
            (product_url, platform, hours),
        )
        return [self._row_to_snapshot(r) for r in rows]

    @staticmethod
    def _row_to_snapshot(row: pyodbc.Row) -> RankingSnapshotRow:
        return RankingSnapshotRow(
            snapshot_id=row.SnapshotID,
            snapshot_at=row.SnapshotAt,
            platform=row.Platform,
            category=row.Category,
            position=row.Position,
            product_url=row.ProductURL,
            product_name=row.ProductName,
            price=row.Price,
            seller_name=row.SellerName,
            image_url=row.ImageURL,
        )

    # ================================================================== #
    # ProductContent
    # ================================================================== #
    def upsert_product_content(
        self,
        *,
        product_id: int,
        original_title: Optional[str] = None,
        ai_title: Optional[str] = None,
        ai_desc: Optional[str] = None,
        keywords: Optional[str] = None,
    ) -> int:
        existing = self.fetch_one(
            "SELECT ContentID FROM ProductContent WHERE ProductID = ?",
            (product_id,),
        )
        if existing:
            cid = int(existing[0])
            self.execute(
                """
                UPDATE ProductContent
                   SET OriginalTitle     = COALESCE(?, OriginalTitle),
                       AIGeneratedTitle  = COALESCE(?, AIGeneratedTitle),
                       AIGeneratedDesc   = COALESCE(?, AIGeneratedDesc),
                       Keywords          = COALESCE(?, Keywords)
                 WHERE ContentID         = ?
                """,
                (original_title, ai_title, ai_desc, keywords, cid),
            )
            return cid

        sql = """
            INSERT INTO ProductContent
                (ProductID, OriginalTitle, AIGeneratedTitle, AIGeneratedDesc, Keywords)
            OUTPUT INSERTED.ContentID
            VALUES (?, ?, ?, ?, ?);
        """
        with self.cursor() as cur:
            cur.execute(sql, (product_id, original_title, ai_title, ai_desc, keywords))
            row = cur.fetchone()
            return int(row[0])

    # ================================================================== #
    # Keywords
    # ================================================================== #
    @staticmethod
    def _normalize_term(term: str) -> str:
        return (term or "").strip().lower()

    def upsert_keyword(
        self,
        *,
        term: str,
        brand_id: Optional[int] = None,
        source: str = "manual",
        is_active: bool = True,
    ) -> tuple[int, bool]:
        """Түлхүүр үг нэмэх / шинэчлэх (idempotent).

        Returns:
            (keyword_id, is_new)
        """
        normalized = self._normalize_term(term)
        if not normalized:
            raise ValueError("term cannot be empty")
        existing = self.fetch_one(
            """
            SELECT KeywordID FROM Keywords
             WHERE NormalizedTerm = ?
               AND ((BrandID IS NULL AND ? IS NULL) OR BrandID = ?)
            """,
            (normalized, brand_id, brand_id),
        )
        if existing:
            kid = int(existing[0])
            self.execute(
                """
                UPDATE Keywords
                   SET Term      = ?,
                       Source    = COALESCE(?, Source),
                       IsActive  = ?,
                       UpdatedAt = SYSUTCDATETIME()
                 WHERE KeywordID = ?
                """,
                (term, source, 1 if is_active else 0, kid),
            )
            return kid, False
        sql = """
            INSERT INTO Keywords (BrandID, Term, NormalizedTerm, Source, IsActive)
            OUTPUT INSERTED.KeywordID
            VALUES (?, ?, ?, ?, ?);
        """
        with self.cursor() as cur:
            cur.execute(sql, (brand_id, term, normalized, source, 1 if is_active else 0))
            row = cur.fetchone()
            return int(row[0]), True

    def list_active_keywords(
        self,
        *,
        brand_id: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> list[KeywordRow]:
        """Идэвхтэй түлхүүр үгийн жагсаалт."""
        where = ["IsActive = 1"]
        params: list[Any] = []
        if brand_id is not None:
            where.append("(BrandID = ? OR BrandID IS NULL)")
            params.append(brand_id)
        sql = "SELECT "
        if limit:
            sql += "TOP (?) "
            params = [limit, *params]
        sql += (
            "KeywordID, BrandID, Term, NormalizedTerm, Source, IsActive, LastScanAt "
            "FROM Keywords WHERE " + " AND ".join(where)
            + " ORDER BY LastScanAt ASC, KeywordID ASC"
        )
        rows = self.fetch_all(sql, params)
        return [
            KeywordRow(
                keyword_id=int(r.KeywordID),
                brand_id=int(r.BrandID) if r.BrandID is not None else None,
                term=r.Term,
                normalized_term=r.NormalizedTerm,
                source=r.Source,
                is_active=bool(r.IsActive),
                last_scan_at=r.LastScanAt,
            )
            for r in rows
        ]

    def mark_keyword_scanned(self, keyword_id: int) -> None:
        self.execute(
            "UPDATE Keywords SET LastScanAt = SYSUTCDATETIME(), "
            "UpdatedAt = SYSUTCDATETIME() WHERE KeywordID = ?",
            (keyword_id,),
        )

    # ================================================================== #
    # KeywordSearchResults
    # ================================================================== #
    def insert_keyword_results_batch(
        self, results: Sequence[KeywordSearchResultInput]
    ) -> int:
        """Top-N барааг batch insert хийнэ. Нэгэн scan-д нэг л дуудна.

        Хоёр газар бичигдэнэ:
          1) `KeywordSearchResults`     — scan-аар бүрэн snapshot
          2) `ProductMetricsHistory`    — time-series для trend (per product)
        """
        if not results:
            return 0
        sql_ksr = """
            INSERT INTO KeywordSearchResults
                (KeywordID, BrandID, Platform, Rank,
                 SearchRankOriginal, SearchRankInWindow,
                 ProductURL, ProductSno, ProductName, Price, DiscountRate,
                 Likes, BuyingNow, ReviewCount, ViewCount,
                 SellCount, MarketFavoritesCount, MarketSatisfactionRatio,
                 MarketSno, MarketName,
                 Score, RawSignals)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params_ksr = [
            (
                r.keyword_id, r.brand_id, r.platform, r.rank,
                r.search_rank_original, r.search_rank_in_window,
                r.product_url, r.product_sno, r.product_name, r.price, r.discount_rate,
                r.likes, r.buying_now, r.review_count, r.view_count,
                r.sell_count, r.market_favorites, r.market_satisfaction,
                r.market_sno, r.market_name,
                r.score, r.raw_signals,
            )
            for r in results
        ]
        with self.cursor() as cur:
            cur.fast_executemany = True
            cur.executemany(sql_ksr, params_ksr)

        # Time-series mirror — only rows with a valid product_sno
        try:
            self._insert_product_metrics_history(results)
        except Exception:  # noqa: BLE001 — history is best-effort
            logger.exception("ProductMetricsHistory write failed (non-fatal).")
        return len(results)

    def _insert_product_metrics_history(
        self, results: Sequence[KeywordSearchResultInput]
    ) -> None:
        rows = [
            (
                r.product_sno, r.platform, r.brand_id,
                r.product_url, r.product_name, r.market_sno, r.market_name,
                r.search_rank_original, r.rank,
                r.price, r.discount_rate,
                r.likes, r.buying_now, r.review_count, r.view_count,
                r.sell_count, r.market_favorites, r.market_satisfaction,
                r.score, "ably_keyword_scout",
            )
            for r in results
            if r.product_sno is not None
        ]
        if not rows:
            return
        sql = """
            INSERT INTO ProductMetricsHistory
                (ProductSno, Platform, BrandID,
                 ProductURL, ProductName, MarketSno, MarketName,
                 SearchRankOriginal, RankInScout,
                 Price, DiscountRate,
                 Likes, BuyingNow, ReviewCount, ViewCount,
                 SellCount, MarketFavoritesCount, MarketSatisfactionRatio,
                 Score, Source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        with self.cursor() as cur:
            cur.fast_executemany = True
            cur.executemany(sql, rows)

    def latest_keyword_results(
        self, keyword_id: int, *, top_n: int = 20
    ) -> list[dict]:
        """Сүүлийн scan-ийн top-N (rank ascending)."""
        rows = self.query_dict(
            """
            SELECT TOP (?) *
              FROM KeywordSearchResults
             WHERE KeywordID = ?
               AND ScanAt = (
                   SELECT MAX(ScanAt) FROM KeywordSearchResults
                    WHERE KeywordID = ?
               )
             ORDER BY Rank ASC
            """,
            (top_n, keyword_id, keyword_id),
        )
        return rows

    # ================================================================== #
    # SystemLogs
    # ================================================================== #
    def log(
        self,
        level: str,
        message: str,
        *,
        source: Optional[str] = None,
        context: Optional[str] = None,
    ) -> None:
        """`SystemLogs` хүснэгтэд бичлэг нэмнэ. Алдаа гаргахгүй (silent)."""
        try:
            self.execute(
                """
                INSERT INTO SystemLogs (Level, Source, Message, Context)
                VALUES (?, ?, ?, ?)
                """,
                (level.upper(), source, message, context),
            )
        except Exception:  # noqa: BLE001 — лог тасрах ёсгүй
            logger.exception("SystemLogs руу бичих үед алдаа гарлаа.")

    def fetch_recent_logs(self, limit: int = 50, level: Optional[str] = None) -> list[pyodbc.Row]:
        if level:
            return self.fetch_all(
                "SELECT TOP (?) * FROM SystemLogs WHERE Level = ? ORDER BY Timestamp DESC",
                (limit, level.upper()),
            )
        return self.fetch_all(
            "SELECT TOP (?) * FROM SystemLogs ORDER BY Timestamp DESC",
            (limit,),
        )


# ---------------------------------------------------------------------------
# Convenience accessor
# ---------------------------------------------------------------------------
def get_db() -> DBManager:
    """Аппликейшний хүрээнд нэг л DBManager-ийг дамжуулах helper."""
    return DBManager.instance()


# ---------------------------------------------------------------------------
# CLI горим: `python -m src.db.db_manager init`
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import sys
    from pathlib import Path

    cmd = sys.argv[1] if len(sys.argv) > 1 else "ping"
    db = get_db()

    if cmd == "init":
        schema = Path(__file__).resolve().parents[2] / "DATABASE_SCHEMA.sql"
        db.ensure_schema(schema)
        print(f"Schema OK: {schema}")
    elif cmd == "ping":
        with db.cursor(commit=False) as cur:
            cur.execute("SELECT @@VERSION;")
            print(cur.fetchone()[0])
    else:
        print(f"Үл мэдэгдэх команд: {cmd}")
        print("Хэрэглээ: python -m src.db.db_manager [init|ping]")
