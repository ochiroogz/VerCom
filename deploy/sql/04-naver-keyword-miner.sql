-- =============================================================================
-- 04-naver-keyword-miner.sql
-- Naver keyword -> 1000 candidates -> detail signals -> top 100 selection.
--
-- USAGE:
--   python scripts/run_migration.py deploy/sql/04-naver-keyword-miner.sql
-- =============================================================================

SET NOCOUNT ON;
GO

-- =====================================================
-- 1. Keyword run header
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'NaverKeywordRuns')
BEGIN
    CREATE TABLE NaverKeywordRuns (
        RunID            BIGINT PRIMARY KEY IDENTITY(1,1),
        Keyword          NVARCHAR(200) NOT NULL,
        NormalizedKeyword NVARCHAR(200) NOT NULL,
        Source           NVARCHAR(50) NOT NULL DEFAULT 'Manual',
        CandidateLimit   INT NOT NULL DEFAULT 1000,
        SelectedLimit    INT NOT NULL DEFAULT 100,
        StartedAt        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        FinishedAt       DATETIME2 NULL,
        Status           NVARCHAR(30) NOT NULL DEFAULT 'Running',
        ErrorMessage     NVARCHAR(1000) NULL,
        Notes            NVARCHAR(1000) NULL
    );

    CREATE INDEX IX_NaverKeywordRuns_Keyword_Date
        ON NaverKeywordRuns(NormalizedKeyword, StartedAt DESC);
    CREATE INDEX IX_NaverKeywordRuns_Status
        ON NaverKeywordRuns(Status, StartedAt DESC);

    PRINT '[OK] Created NaverKeywordRuns';
END
ELSE
    PRINT '[SKIP] NaverKeywordRuns already exists';
GO

-- =====================================================
-- 2. Product-level signals captured per run
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'NaverProductSignals')
BEGIN
    CREATE TABLE NaverProductSignals (
        SignalID         BIGINT PRIMARY KEY IDENTITY(1,1),
        RunID            BIGINT NOT NULL,
        Keyword          NVARCHAR(200) NOT NULL,
        NormalizedKeyword NVARCHAR(200) NOT NULL,
        ProductURL       NVARCHAR(1000) NOT NULL,
        NaverProductID   NVARCHAR(100) NULL,
        SearchRank       INT NOT NULL,
        SelectedRank     INT NULL,
        IsSelected       BIT NOT NULL DEFAULT 0,

        ProductName      NVARCHAR(700) NULL,
        MallName         NVARCHAR(300) NULL,
        Price            INT NULL,
        ImageURL         NVARCHAR(1000) NULL,
        DeliveryText     NVARCHAR(500) NULL,

        PurchaseCount    INT NULL,       -- e.g. "2,789개 구매중"
        LikeCount        INT NULL,       -- 찜 / like signal
        ReviewCount      INT NULL,
        ReviewRating     DECIMAL(4,2) NULL,

        BaseScore        FLOAT NOT NULL DEFAULT 0,
        MomentumScore    FLOAT NOT NULL DEFAULT 0,
        FinalScore       FLOAT NOT NULL DEFAULT 0,
        PreviousScore    FLOAT NULL,
        ScoreDelta       FLOAT NULL,
        PreviousSearchRank INT NULL,
        SearchRankDelta  INT NULL,       -- positive = improved
        PurchaseDelta    INT NULL,
        LikeDelta        INT NULL,
        ReviewDelta      INT NULL,
        ScoreBreakdown   NVARCHAR(MAX) NULL,

        DetailScrapedAt  DATETIME2 NULL,
        RawText          NVARCHAR(MAX) NULL,
        RawData          NVARCHAR(MAX) NULL,
        CreatedAt        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

        CONSTRAINT FK_NaverProductSignals_Run
            FOREIGN KEY (RunID) REFERENCES NaverKeywordRuns(RunID),
        CONSTRAINT UQ_NaverProductSignals_Run_URL
            UNIQUE (RunID, ProductURL)
    );

    CREATE INDEX IX_NaverSignals_Keyword_Selected
        ON NaverProductSignals(NormalizedKeyword, IsSelected, SelectedRank, CreatedAt DESC);
    CREATE INDEX IX_NaverSignals_Product_History
        ON NaverProductSignals(ProductURL, NormalizedKeyword, CreatedAt DESC);
    CREATE INDEX IX_NaverSignals_FinalScore
        ON NaverProductSignals(NormalizedKeyword, FinalScore DESC, CreatedAt DESC);

    PRINT '[OK] Created NaverProductSignals';
END
ELSE
    PRINT '[SKIP] NaverProductSignals already exists';
GO

-- =====================================================
-- 3. Permissions
-- =====================================================
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    GRANT SELECT, INSERT, UPDATE ON dbo.NaverKeywordRuns TO vercom_app;
    GRANT SELECT, INSERT, UPDATE ON dbo.NaverProductSignals TO vercom_app;
    PRINT '[GRANT] vercom_app -> Naver keyword miner tables';
END
GO

PRINT '[DONE] Naver keyword miner migration complete.';
GO
