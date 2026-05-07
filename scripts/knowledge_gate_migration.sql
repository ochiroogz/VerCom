-- =====================================================
-- Migration: KnowledgeGate / WeeklyWinner Ranker (Phase 2A.0)
-- 2026-05-07 — WeeklyWinners table for strict pass-all-rules audit log
--
-- Зорилго:
--   KnowledgeGate агент `KeywordSearchResults`-ийн сүүлийн scan дээр
--   `11-BUSINESS-RULES-DB.md`-ийн БҮХ knowledge rule-ыг (sourcing.* +
--   pricing.*) дамжуулж, **PASS** хийсэн бараа л "WeeklyWinner candidate"
--   гэж тэмдэглэнэ. REJECT row-уудыг audit log болгож, rule calibration
--   loop-д ашиглана. Идэвхтэй цаг үед долоо хоногт 1-5 winner үүсэх
--   таамаглалтай (D12 — quality > quantity).
--
-- Apply (sa account, MSSQL Express remote):
--   $env:SA_PASSWORD = "<sa pwd from .env MSSQL_SA_PASSWORD>"
--   python scripts\run_migration.py scripts\knowledge_gate_migration.sql
--
-- Idempotent — re-runnable safely.
--   * CREATE TABLE wrapped in IF NOT EXISTS guard
--   * CREATE INDEX wrapped in IF NOT EXISTS guards
--   * GRANT statements safe to re-issue
-- =====================================================

USE verComDB;
GO

SET NOCOUNT ON;
GO

-- -----------------------------------------------------
-- 1. WeeklyWinners table — gate decision log (PASS + REJECT)
--    PASS = manual review-ийн кандидат (winner)
--    REJECT = audit log (which rule failed, calibration input)
--    Нэг ScoutResultID + Source хослолд нэг row (UQ_WW_ScoutResult_Source).
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'WeeklyWinners')
BEGIN
    CREATE TABLE WeeklyWinners (
        WinnerID                  BIGINT       PRIMARY KEY IDENTITY(1,1),
        ComputedAt                DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),

        -- Brand / platform / agent identity
        BrandID                   INT          NULL,
        Platform                  NVARCHAR(50) NOT NULL DEFAULT 'ably',
        Source                    NVARCHAR(80) NOT NULL DEFAULT 'KnowledgeGate',

        -- Reference to the source scan (idempotency anchor)
        KeywordID                 INT          NULL,
        ScoutResultID             BIGINT       NULL,           -- KeywordSearchResults.ResultID
        ScanAt                    DATETIME2    NULL,

        -- Product identity (snapshot at gate time)
        ProductSno                BIGINT       NULL,
        ProductURL                NVARCHAR(500) NOT NULL,
        ProductName               NVARCHAR(500) NULL,
        MarketSno                 BIGINT       NULL,
        MarketName                NVARCHAR(200) NULL,

        -- Pricing snapshot
        RetailPrice               INT          NULL,
        DiscountRate              INT          NULL,
        EstimatedCost             INT          NULL,           -- retail × PRICE_COST_RATIO
        EstimatedMarginPct        DECIMAL(5,2) NULL,           -- (retail - cost) / retail × 100
        KeywordMedianPrice        INT          NULL,           -- for market_deviation context

        -- Seasonal context (audit)
        Season                    NVARCHAR(20) NULL,           -- 'Summer' / 'Winter' / ...

        -- Gate result
        GateDecision              NVARCHAR(20) NOT NULL,       -- 'PASS' | 'REJECT'
        PrimaryFailedRule         NVARCHAR(80) NULL,           -- nullable for PASS
        FailedRules               NVARCHAR(MAX) NULL,          -- JSON array [{rule_id, reason}]
        PassedRules               NVARCHAR(MAX) NULL,          -- JSON array of rule_ids checked & passed

        -- Manual verification workflow (P2A0.9)
        ManualVerificationStatus  NVARCHAR(30) NULL,           -- pending | verified_profitable |
                                                                -- verified_unprofitable | skipped | sourcing_unavailable
        ManualVerifiedCost        INT          NULL,
        ManualVerifiedMarginPct   DECIMAL(5,2) NULL,
        ManualSourcePlatform      NVARCHAR(40) NULL,           -- 'sinsang' | '도매꾹' | '1688' | 'manual' | NULL
        ManualNotedAt             DATETIME2    NULL,
        ManualNote                NVARCHAR(500) NULL,

        -- Free-form payload (rule outputs, debug snapshots)
        RawPayload                NVARCHAR(MAX) NULL,

        CONSTRAINT FK_WW_Brand    FOREIGN KEY (BrandID)       REFERENCES Brands(BrandID),
        CONSTRAINT FK_WW_Keyword  FOREIGN KEY (KeywordID)     REFERENCES Keywords(KeywordID),
        CONSTRAINT FK_WW_Result   FOREIGN KEY (ScoutResultID) REFERENCES KeywordSearchResults(ResultID)
    );
    PRINT '  + WeeklyWinners table created';
END
ELSE PRINT '  = WeeklyWinners table already exists';
GO

-- -----------------------------------------------------
-- 2. Indexes
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_WW_Brand_Time'
                 AND object_id = OBJECT_ID('dbo.WeeklyWinners'))
BEGIN
    CREATE INDEX IX_WW_Brand_Time
        ON WeeklyWinners(BrandID, ComputedAt DESC);
    PRINT '  + IX_WW_Brand_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_WW_Decision_Time'
                 AND object_id = OBJECT_ID('dbo.WeeklyWinners'))
BEGIN
    CREATE INDEX IX_WW_Decision_Time
        ON WeeklyWinners(GateDecision, ComputedAt DESC);
    PRINT '  + IX_WW_Decision_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_WW_Keyword_Time'
                 AND object_id = OBJECT_ID('dbo.WeeklyWinners'))
BEGIN
    CREATE INDEX IX_WW_Keyword_Time
        ON WeeklyWinners(KeywordID, ComputedAt DESC);
    PRINT '  + IX_WW_Keyword_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_WW_Manual_Status'
                 AND object_id = OBJECT_ID('dbo.WeeklyWinners'))
BEGIN
    CREATE INDEX IX_WW_Manual_Status
        ON WeeklyWinners(ManualVerificationStatus, ComputedAt DESC)
        WHERE ManualVerificationStatus IS NOT NULL;
    PRINT '  + IX_WW_Manual_Status (filtered)';
END
GO

-- Unique: one gate row per (ScoutResultID, Source) — idempotency.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'UQ_WW_ScoutResult_Source'
                 AND object_id = OBJECT_ID('dbo.WeeklyWinners'))
BEGIN
    CREATE UNIQUE INDEX UQ_WW_ScoutResult_Source
        ON WeeklyWinners(ScoutResultID, Source)
        WHERE ScoutResultID IS NOT NULL;
    PRINT '  + UQ_WW_ScoutResult_Source (filtered unique)';
END
GO

-- -----------------------------------------------------
-- 3. GRANT vercom_app
-- -----------------------------------------------------
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    GRANT SELECT, INSERT, UPDATE ON dbo.WeeklyWinners TO vercom_app;
    PRINT '  + Granted SELECT/INSERT/UPDATE on WeeklyWinners to vercom_app';
END
ELSE PRINT '  ! Skip GRANT: vercom_app role not found';
GO

-- -----------------------------------------------------
-- 4. Convenience view: vw_LatestWeeklyWinners
--    Сүүлийн ComputedAt per (Platform, ScoutResultID, Source)-аар.
-- -----------------------------------------------------
IF OBJECT_ID('dbo.vw_LatestWeeklyWinners', 'V') IS NOT NULL
    DROP VIEW dbo.vw_LatestWeeklyWinners;
GO

CREATE VIEW dbo.vw_LatestWeeklyWinners AS
WITH Ranked AS (
    SELECT
        ww.*,
        ROW_NUMBER() OVER (
            PARTITION BY ww.Platform, ww.ScoutResultID, ww.Source
            ORDER BY ww.ComputedAt DESC
        ) AS rn
      FROM WeeklyWinners ww
     WHERE ww.ScoutResultID IS NOT NULL
)
SELECT *
  FROM Ranked
 WHERE rn = 1;
GO
PRINT '  + vw_LatestWeeklyWinners created';
GO

-- Grant SELECT on the new view
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
   AND OBJECT_ID('dbo.vw_LatestWeeklyWinners', 'V') IS NOT NULL
BEGIN
    GRANT SELECT ON dbo.vw_LatestWeeklyWinners TO vercom_app;
    PRINT '  + Granted SELECT on vw_LatestWeeklyWinners to vercom_app';
END
GO

-- -----------------------------------------------------
-- 5. Convenience view: vw_PendingWeeklyWinners
--    PASS row-уудаас manual review хүлээж байгаа candidate-уудыг буцаана.
--    MorningBrief / `review_winners` CLI-аас энэ view-ыг уншдаг.
-- -----------------------------------------------------
IF OBJECT_ID('dbo.vw_PendingWeeklyWinners', 'V') IS NOT NULL
    DROP VIEW dbo.vw_PendingWeeklyWinners;
GO

CREATE VIEW dbo.vw_PendingWeeklyWinners AS
SELECT TOP (1000)
       ww.WinnerID,
       ww.ComputedAt,
       ww.BrandID,
       b.BrandCode,
       ww.KeywordID,
       k.Term            AS KeywordText,
       ww.Platform,
       ww.ProductSno,
       ww.ProductURL,
       ww.ProductName,
       ww.MarketName,
       ww.RetailPrice,
       ww.EstimatedCost,
       ww.EstimatedMarginPct,
       ww.KeywordMedianPrice,
       ww.Season,
       ww.PassedRules,
       ww.ManualVerificationStatus
  FROM WeeklyWinners ww
  LEFT JOIN Brands   b ON b.BrandID   = ww.BrandID
  LEFT JOIN Keywords k ON k.KeywordID = ww.KeywordID
 WHERE ww.GateDecision = 'PASS'
   AND (ww.ManualVerificationStatus IS NULL
        OR ww.ManualVerificationStatus = 'pending')
 ORDER BY ww.ComputedAt DESC;
GO
PRINT '  + vw_PendingWeeklyWinners created';
GO

IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
   AND OBJECT_ID('dbo.vw_PendingWeeklyWinners', 'V') IS NOT NULL
BEGIN
    GRANT SELECT ON dbo.vw_PendingWeeklyWinners TO vercom_app;
    PRINT '  + Granted SELECT on vw_PendingWeeklyWinners to vercom_app';
END
GO

PRINT '';
PRINT '=========================================================';
PRINT 'Migration complete. Verify with:';
PRINT '  SELECT name FROM sys.tables WHERE name = ''WeeklyWinners'';';
PRINT '  SELECT name FROM sys.views  WHERE name LIKE ''vw_%WeeklyWinners%'';';
PRINT '  SELECT GateDecision, COUNT(*) FROM WeeklyWinners GROUP BY GateDecision;';
PRINT '=========================================================';
GO
