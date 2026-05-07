-- =====================================================
-- Migration: PriceAdvisor (Path C, Phase 1.5b lightweight)
-- 2026-05-07 — ProductDecisions table for daily pricing snapshot
--
-- Зорилго:
--   PriceAdvisor агент `KeywordSearchResults`-ийн сүүлийн scan-аас top-N
--   competitor бараа уншиж, RuleEngine-ийн pricing rule (2.0x → 4.0x
--   progression, min_low_cost, stuck_at_2x)-аар RecommendedPrice + Margin%
--   тооцон энэ хүснэгтэд хадгалдаг (нэг scan = нэг snapshot per product).
--
-- Apply (sa account, MSSQL Express remote):
--   $env:SA_PASSWORD = "<sa pwd from .env MSSQL_SA_PASSWORD>"
--   python scripts\run_migration.py scripts\price_advisor_migration.sql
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
-- 1. ProductDecisions table — pricing recommendation log
--    Бүрд per product, per scan. (UQ_PD_Product_Scan дэх unique-аар нэг
--    scan-д давхардаагүй row үүснэ.)
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'ProductDecisions')
BEGIN
    CREATE TABLE ProductDecisions (
        DecisionID         BIGINT       PRIMARY KEY IDENTITY(1,1),
        ComputedAt         DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),

        -- Brand / platform / agent identity
        BrandID            INT          NULL,
        Platform           NVARCHAR(50) NOT NULL DEFAULT 'ably',
        Source             NVARCHAR(80) NOT NULL DEFAULT 'PriceAdvisor',

        -- Reference to the product (competitor SKU sampled from KSR)
        ProductSno         BIGINT       NULL,
        ProductURL         NVARCHAR(500) NOT NULL,
        ProductName        NVARCHAR(500) NULL,
        MarketSno          BIGINT       NULL,
        MarketName         NVARCHAR(200) NULL,

        -- Reference to the source scan (idempotency anchor)
        KeywordID          INT          NULL,
        ScoutResultID      BIGINT       NULL,           -- KeywordSearchResults.ResultID
        ScanAt             DATETIME2    NULL,           -- = KeywordSearchResults.ScanAt

        -- Pricing inputs
        RetailPrice        INT          NULL,           -- competitor retail (KRW)
        DiscountRate       INT          NULL,
        EstimatedCost      INT          NULL,           -- retail × PRICE_COST_RATIO
        CostRatio          DECIMAL(5,4) NULL,           -- ratio applied (e.g. 0.2000)

        -- Pricing outputs (rule engine result)
        RecommendedPrice   INT          NULL,
        TargetMarginPct    DECIMAL(5,2) NULL,           -- env target (e.g. 50.00)
        MarginPct          DECIMAL(5,2) NULL,           -- realized on RecommendedPrice
        CurrentMultiplier  DECIMAL(5,2) NULL,           -- retail / cost  (sanity)
        SuggestedMultiplier DECIMAL(5,2) NULL,

        -- Decision metadata
        Decision           NVARCHAR(40) NOT NULL,       -- Lift | Hold | FloorPrice |
                                                        -- InvestigateUpsell | Skip
        DecisionReason     NVARCHAR(500) NULL,
        RuleID             NVARCHAR(80) NULL,
        Severity           NVARCHAR(20) NULL,           -- INFO | LOW | MEDIUM | HIGH

        -- Velocity proxy used (Phase 1.5: no real sales data — use SellGrowth /
        -- TrackedMinutes from vw_ProductTrend, fall back to 0.0)
        VelocityProxyDaily DECIMAL(8,3) NULL,

        -- Free-form payload (rule-specific extras, weights, breakdowns)
        RawPayload         NVARCHAR(MAX) NULL,

        CONSTRAINT FK_PD_Brand     FOREIGN KEY (BrandID)       REFERENCES Brands(BrandID),
        CONSTRAINT FK_PD_Keyword   FOREIGN KEY (KeywordID)     REFERENCES Keywords(KeywordID),
        CONSTRAINT FK_PD_Result    FOREIGN KEY (ScoutResultID) REFERENCES KeywordSearchResults(ResultID)
    );
    PRINT '  + ProductDecisions table created';
END
ELSE PRINT '  = ProductDecisions table already exists';
GO

-- -----------------------------------------------------
-- 2. Indexes
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PD_Product_Time'
                 AND object_id = OBJECT_ID('dbo.ProductDecisions'))
BEGIN
    CREATE INDEX IX_PD_Product_Time
        ON ProductDecisions(Platform, ProductSno, ComputedAt DESC);
    PRINT '  + IX_PD_Product_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PD_Brand_Time'
                 AND object_id = OBJECT_ID('dbo.ProductDecisions'))
BEGIN
    CREATE INDEX IX_PD_Brand_Time
        ON ProductDecisions(BrandID, ComputedAt DESC);
    PRINT '  + IX_PD_Brand_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PD_Decision_Time'
                 AND object_id = OBJECT_ID('dbo.ProductDecisions'))
BEGIN
    CREATE INDEX IX_PD_Decision_Time
        ON ProductDecisions(Decision, ComputedAt DESC);
    PRINT '  + IX_PD_Decision_Time';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PD_Keyword_Time'
                 AND object_id = OBJECT_ID('dbo.ProductDecisions'))
BEGIN
    CREATE INDEX IX_PD_Keyword_Time
        ON ProductDecisions(KeywordID, ComputedAt DESC);
    PRINT '  + IX_PD_Keyword_Time';
END
GO

-- Unique constraint: one decision per (ScoutResultID, Source) — re-running
-- the agent on the same scan should not double-write.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'UQ_PD_ScoutResult_Source'
                 AND object_id = OBJECT_ID('dbo.ProductDecisions'))
BEGIN
    CREATE UNIQUE INDEX UQ_PD_ScoutResult_Source
        ON ProductDecisions(ScoutResultID, Source)
        WHERE ScoutResultID IS NOT NULL;
    PRINT '  + UQ_PD_ScoutResult_Source (filtered unique)';
END
GO

-- -----------------------------------------------------
-- 3. Grant CRUD to vercom_app
--    PriceAdvisor агент vercom_app данcаар бичнэ. SELECT/INSERT эрхийг
--    шинэ хүснэгтэд оноох ёстой. (UPDATE-ийг хожим pricing-override
--    workflow-д шаардагдвал нэмж болно.)
-- -----------------------------------------------------
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    GRANT SELECT, INSERT, UPDATE ON dbo.ProductDecisions TO vercom_app;
    PRINT '  + Granted SELECT/INSERT/UPDATE on ProductDecisions to vercom_app';
END
ELSE PRINT '  ! Skip GRANT: vercom_app role not found';
GO

-- View permission must be re-granted after CREATE VIEW (next batch).

-- -----------------------------------------------------
-- 4. Convenience view: vw_LatestProductDecisions
--    Сүүлийн `ComputedAt` per (Platform, ProductSno, Source) хослолоор
--    нэг row буцаана. Daily brief, dashboard-д хялбар JOIN-д ашиглана.
-- -----------------------------------------------------
IF OBJECT_ID('dbo.vw_LatestProductDecisions', 'V') IS NOT NULL
    DROP VIEW dbo.vw_LatestProductDecisions;
GO

CREATE VIEW dbo.vw_LatestProductDecisions AS
WITH Ranked AS (
    SELECT
        pd.*,
        ROW_NUMBER() OVER (
            PARTITION BY pd.Platform, pd.ProductSno, pd.Source
            ORDER BY pd.ComputedAt DESC
        ) AS rn
      FROM ProductDecisions pd
     WHERE pd.ProductSno IS NOT NULL
)
SELECT *
  FROM Ranked
 WHERE rn = 1;
GO
PRINT '  + vw_LatestProductDecisions created';
GO

-- Grant SELECT on the new view (must be after CREATE VIEW)
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
   AND OBJECT_ID('dbo.vw_LatestProductDecisions', 'V') IS NOT NULL
BEGIN
    GRANT SELECT ON dbo.vw_LatestProductDecisions TO vercom_app;
    PRINT '  + Granted SELECT on vw_LatestProductDecisions to vercom_app';
END
GO

-- Path B prep: also re-issue SELECT on vw_ProductTrend (may have been
-- created by product_metrics_migration.sql before vercom_app existed).
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
   AND OBJECT_ID('dbo.vw_ProductTrend', 'V') IS NOT NULL
BEGIN
    GRANT SELECT ON dbo.vw_ProductTrend TO vercom_app;
    PRINT '  + Granted SELECT on vw_ProductTrend to vercom_app';
END
GO

PRINT '';
PRINT '=========================================================';
PRINT 'Migration complete. Verify with:';
PRINT '  SELECT name FROM sys.tables WHERE name = ''ProductDecisions'';';
PRINT '  SELECT name FROM sys.views  WHERE name = ''vw_LatestProductDecisions'';';
PRINT '  SELECT name FROM sys.indexes';
PRINT '   WHERE object_id = OBJECT_ID(''ProductDecisions'')';
PRINT '     AND name LIKE ''IX_PD_%'' OR name LIKE ''UQ_PD_%'';';
PRINT '=========================================================';
GO
