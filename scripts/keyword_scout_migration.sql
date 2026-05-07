-- =====================================================
-- Migration: AblyKeywordScout (Phase 1, 2026-05-02)
-- Idempotent — safely re-runnable.
-- =====================================================
-- Apply with sa (DDL permission required):
--   sqlcmd -S 211.248.55.136 -U sa -P <password> -d verComDB -i scripts\keyword_scout_migration.sql
-- Or trusted (admin Windows session):
--   sqlcmd -S 211.248.55.136 -E -d verComDB -i scripts\keyword_scout_migration.sql
-- =====================================================

USE verComDB;
GO

-- ---------- Keywords ----------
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
    PRINT 'Created table: Keywords';
END
ELSE PRINT 'Skip (exists): Keywords';
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Keywords_Active')
    CREATE INDEX IX_Keywords_Active ON Keywords(IsActive, BrandID);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Keywords_LastScan')
    CREATE INDEX IX_Keywords_LastScan ON Keywords(LastScanAt, IsActive);
GO

-- ---------- KeywordSearchResults ----------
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
    PRINT 'Created table: KeywordSearchResults';
END
ELSE PRINT 'Skip (exists): KeywordSearchResults';
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Keyword_Time')
    CREATE INDEX IX_KSR_Keyword_Time ON KeywordSearchResults(KeywordID, ScanAt DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Product_Time')
    CREATE INDEX IX_KSR_Product_Time ON KeywordSearchResults(ProductURL, ScanAt DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_KSR_Brand_Time')
    CREATE INDEX IX_KSR_Brand_Time ON KeywordSearchResults(BrandID, ScanAt DESC);
GO

-- ---------- Grant CRUD to vercom_app ----------
-- AblyKeywordScout агент vercom_app данcаар DML хийнэ. SELECT/INSERT/UPDATE
-- эрхийг шинэ 2 хүснэгтэд оноох ёстой.
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    GRANT SELECT, INSERT, UPDATE ON dbo.Keywords TO vercom_app;
    GRANT SELECT, INSERT, UPDATE ON dbo.KeywordSearchResults TO vercom_app;
    PRINT 'Granted SELECT/INSERT/UPDATE on new tables to vercom_app';
END
ELSE PRINT 'Skip (no role): vercom_app not found';
GO

PRINT '=== Migration done ===';
SELECT name FROM sys.tables WHERE name IN ('Keywords','KeywordSearchResults') ORDER BY name;
GO
