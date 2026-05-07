-- =====================================================
-- Migration: ProductMetrics columns + history table + trend view
-- 2026-05-07 — pivot to detail-API structured signals
--
-- Apply (sa account, MSSQL Express):
--   sqlcmd -S 211.248.55.136 -U sa -P "<pwd>" -d verComDB ^
--          -i scripts\product_metrics_migration.sql
--
-- Idempotent — re-runnable safely. All ALTER TABLE add new NULLABLE columns,
-- CREATE TABLE / VIEW use IF NOT EXISTS guards.
-- =====================================================

SET NOCOUNT ON;
GO

-- -----------------------------------------------------
-- 1. KeywordSearchResults: extra columns (NULLABLE)
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id = OBJECT_ID('dbo.KeywordSearchResults')
                 AND name = 'SellCount')
BEGIN
    ALTER TABLE KeywordSearchResults ADD SellCount INT NULL;
    PRINT '  + KeywordSearchResults.SellCount';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id = OBJECT_ID('dbo.KeywordSearchResults')
                 AND name = 'MarketFavoritesCount')
BEGIN
    ALTER TABLE KeywordSearchResults ADD MarketFavoritesCount INT NULL;
    PRINT '  + KeywordSearchResults.MarketFavoritesCount';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id = OBJECT_ID('dbo.KeywordSearchResults')
                 AND name = 'MarketSatisfactionRatio')
BEGIN
    ALTER TABLE KeywordSearchResults ADD MarketSatisfactionRatio DECIMAL(5,2) NULL;
    PRINT '  + KeywordSearchResults.MarketSatisfactionRatio';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id = OBJECT_ID('dbo.KeywordSearchResults')
                 AND name = 'MarketSno')
BEGIN
    ALTER TABLE KeywordSearchResults ADD MarketSno BIGINT NULL;
    PRINT '  + KeywordSearchResults.MarketSno';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id = OBJECT_ID('dbo.KeywordSearchResults')
                 AND name = 'MarketName')
BEGIN
    ALTER TABLE KeywordSearchResults ADD MarketName NVARCHAR(200) NULL;
    PRINT '  + KeywordSearchResults.MarketName';
END
GO

-- -----------------------------------------------------
-- 2. ProductMetricsHistory — pure time-series (per product)
-- -----------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'ProductMetricsHistory')
BEGIN
    CREATE TABLE ProductMetricsHistory (
        MetricID                BIGINT       PRIMARY KEY IDENTITY(1,1),
        ObservedAt              DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME(),
        ProductSno              BIGINT       NOT NULL,
        Platform                NVARCHAR(50) NOT NULL DEFAULT 'ably',
        BrandID                 INT          NULL,
        ProductURL              NVARCHAR(500) NULL,
        ProductName             NVARCHAR(500) NULL,
        MarketSno               BIGINT       NULL,
        MarketName              NVARCHAR(200) NULL,
        SearchRankOriginal      INT          NULL,
        RankInScout             INT          NULL,
        Price                   INT          NULL,
        DiscountRate            INT          NULL,
        Likes                   INT          NULL,
        BuyingNow               INT          NULL,
        ReviewCount             INT          NULL,
        ViewCount               INT          NULL,
        SellCount               INT          NULL,
        MarketFavoritesCount    INT          NULL,
        MarketSatisfactionRatio DECIMAL(5,2) NULL,
        Score                   FLOAT        NULL,
        Source                  NVARCHAR(80) NULL,    -- agent/scan name
        CONSTRAINT FK_PMH_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
    );
    PRINT '  + ProductMetricsHistory table created';
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PMH_Product_Time'
                 AND object_id = OBJECT_ID('dbo.ProductMetricsHistory'))
BEGIN
    CREATE INDEX IX_PMH_Product_Time
        ON ProductMetricsHistory(ProductSno, ObservedAt DESC);
    PRINT '  + IX_PMH_Product_Time';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PMH_Brand_Time'
                 AND object_id = OBJECT_ID('dbo.ProductMetricsHistory'))
BEGIN
    CREATE INDEX IX_PMH_Brand_Time
        ON ProductMetricsHistory(BrandID, ObservedAt DESC);
    PRINT '  + IX_PMH_Brand_Time';
END
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_PMH_Market_Time'
                 AND object_id = OBJECT_ID('dbo.ProductMetricsHistory'))
BEGIN
    CREATE INDEX IX_PMH_Market_Time
        ON ProductMetricsHistory(MarketSno, ObservedAt DESC);
    PRINT '  + IX_PMH_Market_Time';
END
GO

-- -----------------------------------------------------
-- 3. vw_ProductTrend — quick trend lookup (latest + delta)
--    SELECT TOP 50 * FROM vw_ProductTrend
--      WHERE Observations >= 2
--      ORDER BY LikesGrowth DESC;
-- -----------------------------------------------------
IF OBJECT_ID('dbo.vw_ProductTrend', 'V') IS NOT NULL
    DROP VIEW dbo.vw_ProductTrend;
GO

CREATE VIEW dbo.vw_ProductTrend AS
WITH Bounds AS (
    SELECT
        ProductSno,
        MIN(ObservedAt) AS FirstSeenAt,
        MAX(ObservedAt) AS LastSeenAt,
        COUNT(*)        AS Observations,
        MIN(Likes)      AS MinLikes,
        MAX(Likes)      AS MaxLikes,
        MIN(SellCount)  AS MinSell,
        MAX(SellCount)  AS MaxSell,
        MIN(ReviewCount) AS MinReview,
        MAX(ReviewCount) AS MaxReview,
        MIN(Price)      AS MinPrice,
        MAX(Price)      AS MaxPrice
    FROM ProductMetricsHistory
    GROUP BY ProductSno
),
Latest AS (
    SELECT
        ProductSno,
        ProductName,
        ProductURL,
        MarketName,
        BrandID,
        Likes,
        BuyingNow,
        SellCount,
        ReviewCount,
        Price,
        DiscountRate,
        Score,
        ObservedAt,
        ROW_NUMBER() OVER (
            PARTITION BY ProductSno ORDER BY ObservedAt DESC
        ) AS rn
    FROM ProductMetricsHistory
)
SELECT
    b.ProductSno,
    l.ProductName,
    l.ProductURL,
    l.MarketName,
    l.BrandID,
    b.FirstSeenAt,
    b.LastSeenAt,
    b.Observations,
    l.Likes               AS LatestLikes,
    l.SellCount           AS LatestSellCount,
    l.ReviewCount         AS LatestReviewCount,
    l.Price               AS LatestPrice,
    l.DiscountRate        AS LatestDiscountRate,
    l.Score               AS LatestScore,
    -- Growth metrics (max - min within history window)
    (b.MaxLikes  - b.MinLikes)  AS LikesGrowth,
    (b.MaxSell   - b.MinSell)   AS SellGrowth,
    (b.MaxReview - b.MinReview) AS ReviewGrowth,
    (b.MaxPrice  - b.MinPrice)  AS PriceDelta,
    DATEDIFF(MINUTE, b.FirstSeenAt, b.LastSeenAt) AS TrackedMinutes
FROM Bounds b
JOIN Latest l ON l.ProductSno = b.ProductSno AND l.rn = 1;
GO
PRINT '  + vw_ProductTrend created';
GO

PRINT '';
PRINT '=========================================================';
PRINT 'Migration complete. Verify with:';
PRINT '  SELECT TOP 3 name FROM sys.columns';
PRINT '   WHERE object_id = OBJECT_ID(''KeywordSearchResults'')';
PRINT '     AND name IN (''SellCount'',''MarketFavoritesCount'',''MarketSno'');';
PRINT '  SELECT name FROM sys.tables WHERE name = ''ProductMetricsHistory'';';
PRINT '  SELECT name FROM sys.views  WHERE name = ''vw_ProductTrend'';';
PRINT '=========================================================';
GO
