"""migrate_keyword_scout.py — One-off idempotent migration for AblyKeywordScout.

Adds 2 tables (Keywords + KeywordSearchResults) ONLY IF they don't exist.
Same shape as DATABASE_SCHEMA.sql §4c/§4d but wrapped in IF NOT EXISTS so it
can be re-run safely without colliding with existing tables/indexes.

Usage:
    python -m scripts.migrate_keyword_scout
"""
from __future__ import annotations

import sys

from loguru import logger

from src.db import get_db
from src.utils.logging import configure_logging


STATEMENTS = [
    # --- Keywords table ---
    """
    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'Keywords')
    BEGIN
        CREATE TABLE Keywords (
            KeywordID         INT PRIMARY KEY IDENTITY(1,1),
            BrandID           INT NULL,
            Term              NVARCHAR(100) NOT NULL,
            NormalizedTerm    NVARCHAR(100) NOT NULL,
            Source            NVARCHAR(30) NOT NULL DEFAULT 'manual',
            IsActive          BIT NOT NULL DEFAULT 1,
            LastScanAt        DATETIME2 NULL,
            Notes             NVARCHAR(500),
            CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            CONSTRAINT UQ_Keywords UNIQUE (BrandID, NormalizedTerm),
            CONSTRAINT FK_Keywords_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
        );
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Keywords_Active')
        CREATE INDEX IX_Keywords_Active ON Keywords(IsActive, BrandID);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Keywords_LastScan')
        CREATE INDEX IX_Keywords_LastScan ON Keywords(LastScanAt, IsActive);
    """,
    # --- KeywordSearchResults table ---
    """
    IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'KeywordSearchResults')
    BEGIN
        CREATE TABLE KeywordSearchResults (
            ResultID           BIGINT PRIMARY KEY IDENTITY(1,1),
            ScanAt             DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            KeywordID          INT NOT NULL,
            BrandID            INT NULL,
            Platform           NVARCHAR(50) NOT NULL DEFAULT 'ably',
            Rank               INT NOT NULL,
            SearchRankOriginal INT NULL,
            SearchRankInWindow INT NULL,
            ProductURL         NVARCHAR(500) NOT NULL,
            ProductSno         BIGINT NULL,
            ProductName        NVARCHAR(500),
            Price              INT,
            DiscountRate       INT NULL,
            Likes              INT NULL,
            BuyingNow          INT NULL,
            ReviewCount        INT NULL,
            ViewCount          INT NULL,
            Score              FLOAT NOT NULL,
            RawSignals         NVARCHAR(MAX),
            CONSTRAINT FK_KSR_Keyword FOREIGN KEY (KeywordID) REFERENCES Keywords(KeywordID),
            CONSTRAINT FK_KSR_Brand   FOREIGN KEY (BrandID)   REFERENCES Brands(BrandID)
        );
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Keyword_Time')
        CREATE INDEX IX_KSR_Keyword_Time ON KeywordSearchResults(KeywordID, ScanAt DESC);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Product_Time')
        CREATE INDEX IX_KSR_Product_Time ON KeywordSearchResults(ProductURL, ScanAt DESC);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Brand_Time')
        CREATE INDEX IX_KSR_Brand_Time ON KeywordSearchResults(BrandID, ScanAt DESC);
    """,
]


def main() -> int:
    configure_logging()
    db = get_db()
    for i, stmt in enumerate(STATEMENTS, start=1):
        try:
            db.execute(stmt)
            logger.info("[{}/{}] OK", i, len(STATEMENTS))
        except Exception as exc:  # noqa: BLE001
            logger.exception("[{}/{}] FAILED: {}", i, len(STATEMENTS), exc)
            return 1
    # Verify
    tbls = db.fetch_all(
        "SELECT name FROM sys.tables WHERE name IN ('Keywords','KeywordSearchResults')"
    )
    found = sorted(r.name for r in tbls)
    logger.success("Migration done. Tables present: {}", found)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
