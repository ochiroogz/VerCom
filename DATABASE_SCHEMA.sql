-- ============================================================
-- VerCom MSSQL Schema (Phase 1 MVP — Multi-Brand Enabled)
-- ============================================================
-- Multi-brand architecture details: docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md
-- Phase 2/3 нэмэх хүснэгтүүд: docs/business-knowledge/09-NEW-ARCHITECTURE-PROPOSAL.md

-- =====================================================
-- 0. Brands ⭐ NEW (multi-tenant tenant registry)
-- =====================================================
CREATE TABLE Brands (
    BrandID           INT PRIMARY KEY IDENTITY(1,1),
    BrandCode         NVARCHAR(20) UNIQUE NOT NULL,  -- 'M_BRAND', 'F_BRAND' (internal code)
    BrandName         NVARCHAR(100) NOT NULL,        -- Public brand display name
    TargetGender      NVARCHAR(10) NOT NULL,         -- 'men', 'women', 'unisex'
    CompanyName       NVARCHAR(200),                 -- 사업자 법인/개인사업자명
    BusinessRegNo     NVARCHAR(50),                  -- 사업자등록번호 (optionally masked)
    TaxType           NVARCHAR(20),                  -- '간이', '일반'
    YouthExempt       BIT NOT NULL DEFAULT 0,        -- 청년창업 세액감면 eligible
    BankName          NVARCHAR(100),                 -- 국민은행 / 신한은행 etc. (NO account number here!)
    SmartStoreURL     NVARCHAR(500),                 -- Public Smart Store URL
    ActiveSince       DATE,
    Status            NVARCHAR(20) NOT NULL DEFAULT 'Active',  -- 'Active', 'Paused', 'Archived'
    Notes             NVARCHAR(MAX),
    CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE INDEX IX_Brands_Code ON Brands(BrandCode);
CREATE INDEX IX_Brands_Status ON Brands(Status);

-- =====================================================
-- 0b. BrandPlatforms ⭐ NEW — Per-brand platform enrollment
-- =====================================================
CREATE TABLE BrandPlatforms (
    BrandPlatformID   INT PRIMARY KEY IDENTITY(1,1),
    BrandID           INT NOT NULL,
    Platform          NVARCHAR(50) NOT NULL,         -- 'ably', 'hiver', '4910', 'lookpin', 'brandi', 'zigzag', 'smartstore'
    SellerID          NVARCHAR(100),                 -- Platform-specific seller ID (if known)
    EntryStatus       NVARCHAR(30) NOT NULL DEFAULT 'Planned',  -- 'Planned','Applied','Pending','Live','Paused','Rejected'
    LiveSince         DATE,
    PriorityRank      INT,                           -- 1=primary entry, 2=secondary
    Notes             NVARCHAR(MAX),
    CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_BrandPlatforms_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID),
    CONSTRAINT UQ_BrandPlatforms UNIQUE (BrandID, Platform)
);
CREATE INDEX IX_BrandPlatforms_Brand ON BrandPlatforms(BrandID);
CREATE INDEX IX_BrandPlatforms_EntryStatus ON BrandPlatforms(EntryStatus);

-- =====================================================
-- 1. Products — Main product registry (brand-scoped)
-- =====================================================
CREATE TABLE Products (
    ProductID         INT PRIMARY KEY IDENTITY(1,1),
    BrandID           INT NULL,                      -- ⭐ NEW multi-tenant FK (NULL during pilot migration)
    SourceURL         NVARCHAR(500) NOT NULL,
    SinsangURL        NVARCHAR(500),
    SourcePlatform    NVARCHAR(50) NOT NULL,
    ProductName       NVARCHAR(500),
    Description       NVARCHAR(MAX),
    AblyPrice         INT,
    SinsangPrice      INT,
    ProfitMargin      DECIMAL(5,2),
    Status            NVARCHAR(50) NOT NULL,         -- 'Spotted', 'Candidate', 'Rejected', 'Tracking', 'Sourced', 'Listed', 'Ignored'
    StatusReason      NVARCHAR(500),
    CurrentStage      INT DEFAULT 1,
    HeroProductScore  FLOAT,
    CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_Products_SourceURL UNIQUE (SourceURL),
    CONSTRAINT FK_Products_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
);
CREATE INDEX IX_Products_Status ON Products(Status);
CREATE INDEX IX_Products_Platform ON Products(SourcePlatform);
CREATE INDEX IX_Products_Brand ON Products(BrandID);

-- =====================================================
-- 2. ProductContent — AI-generated copy
-- =====================================================
CREATE TABLE ProductContent (
    ContentID         INT PRIMARY KEY IDENTITY(1,1),
    ProductID         INT NOT NULL,
    BrandID           INT NULL,                      -- denormalized for query speed
    OriginalTitle     NVARCHAR(500),
    AIGeneratedTitle  NVARCHAR(500),
    AIGeneratedDesc   NVARCHAR(MAX),
    Keywords          NVARCHAR(MAX),
    TargetPlatform    NVARCHAR(50),
    GeneratedAt       DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_ProductContent_Products FOREIGN KEY (ProductID) REFERENCES Products(ProductID),
    CONSTRAINT FK_ProductContent_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
);
CREATE INDEX IX_ProductContent_Product ON ProductContent(ProductID);
CREATE INDEX IX_ProductContent_Brand ON ProductContent(BrandID);

-- =====================================================
-- 3. RankingSnapshots — Time-series ranking data
-- =====================================================
CREATE TABLE RankingSnapshots (
    SnapshotID        BIGINT PRIMARY KEY IDENTITY(1,1),
    SnapshotAt        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    BrandID           INT NULL,                      -- ⭐ NEW: NULL for global/public trends, set if own-SKU
    Platform          NVARCHAR(50) NOT NULL,
    Category          NVARCHAR(100),
    Position          INT NOT NULL,
    ProductURL        NVARCHAR(500) NOT NULL,
    ProductName       NVARCHAR(500),
    Price             INT,
    SellerName        NVARCHAR(200),
    ImageURL          NVARCHAR(500),
    RawData           NVARCHAR(MAX),
    CONSTRAINT FK_Snapshots_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
);
CREATE INDEX IX_Snapshots_Date_Platform ON RankingSnapshots(SnapshotAt DESC, Platform);
CREATE INDEX IX_Snapshots_ProductURL ON RankingSnapshots(ProductURL, SnapshotAt DESC);
CREATE INDEX IX_Snapshots_Category ON RankingSnapshots(Platform, Category, SnapshotAt DESC);
CREATE INDEX IX_Snapshots_Brand ON RankingSnapshots(BrandID, SnapshotAt DESC);

-- =====================================================
-- 4a. SeasonalKeywords ⭐ NEW — Season-based keyword filter
-- =====================================================
-- Purpose: Зуны эхлэлийн үед "니트/후드/패딩" product-уудыг exclude хийж,
--          "반팔/린넨/쿨" зэрэг summer-specific items-ыг highlight хийхэд зориулсан.
CREATE TABLE SeasonalKeywords (
    KeywordID         INT PRIMARY KEY IDENTITY(1,1),
    Keyword           NVARCHAR(100) NOT NULL,
    NormalizedKeyword NVARCHAR(100) NOT NULL,            -- lowercase + trim for matching
    Season            NVARCHAR(20) NOT NULL,             -- 'Spring','Summer','Fall','Winter','All'
    Polarity          NVARCHAR(10) NOT NULL,             -- 'Include' or 'Exclude'
    Priority          INT NOT NULL DEFAULT 2,            -- 1=primary, 2=secondary, 3=hint
    Category          NVARCHAR(50),                      -- 'Top','Bottom','Dress','Outer','Accessory','Material','Other'
    Source            NVARCHAR(50) NOT NULL DEFAULT 'Manual',  -- 'Manual','NaverTrends','DataDerived'
    Notes             NVARCHAR(500),
    IsActive          BIT NOT NULL DEFAULT 1,
    CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_SeasonalKeywords UNIQUE (NormalizedKeyword, Season, Polarity)
);
CREATE INDEX IX_SeasonalKeywords_Season ON SeasonalKeywords(Season, IsActive);
CREATE INDEX IX_SeasonalKeywords_Polarity ON SeasonalKeywords(Polarity, Season, IsActive);
GO

-- =====================================================
-- 4b. ProductSeasonalTags ⭐ NEW — Product-to-keyword match results
-- =====================================================
-- Denormalized for fast query; one row per (product × keyword) match.
-- Upserted each time TrendHunter scans a product.
CREATE TABLE ProductSeasonalTags (
    TagID             BIGINT PRIMARY KEY IDENTITY(1,1),
    ProductURL        NVARCHAR(500) NOT NULL,
    ProductID         INT NULL,                          -- FK after Products insert
    KeywordID         INT NOT NULL,
    Season            NVARCHAR(20) NOT NULL,
    Polarity          NVARCHAR(10) NOT NULL,
    MatchedText       NVARCHAR(500),                     -- what substring matched
    TaggedAt          DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_SeasonalTags_Keyword FOREIGN KEY (KeywordID) REFERENCES SeasonalKeywords(KeywordID),
    CONSTRAINT UQ_SeasonalTags UNIQUE (ProductURL, KeywordID)
);
CREATE INDEX IX_SeasonalTags_ProductURL ON ProductSeasonalTags(ProductURL);
CREATE INDEX IX_SeasonalTags_ProductID ON ProductSeasonalTags(ProductID);
CREATE INDEX IX_SeasonalTags_Polarity ON ProductSeasonalTags(Season, Polarity);
GO

-- =====================================================
-- 4c. Keywords ⭐ NEW — Search-keyword registry (Ably + future platforms)
-- =====================================================
-- Purpose: AblyKeywordScout (Phase 1) нь эдгээр түлхүүр үг бүрээр Ably search
--          хийж rank 100-300 window-аас top 20 product-ыг олдог.
-- Source:  Initial seed-ийг `config/naver_keywords.txt`-аас.
--          Ирээдүйд datalab.naver.com-аас auto-refresh (Phase 2).
CREATE TABLE Keywords (
    KeywordID         INT PRIMARY KEY IDENTITY(1,1),
    BrandID           INT NULL,                          -- NULL = global, set = brand-scoped
    Term              NVARCHAR(100) NOT NULL,
    NormalizedTerm    NVARCHAR(100) NOT NULL,            -- lowercase + trim, used for dedupe
    Source            NVARCHAR(30) NOT NULL DEFAULT 'manual',  -- 'manual','datalab','derived'
    IsActive          BIT NOT NULL DEFAULT 1,
    LastScanAt        DATETIME2 NULL,                    -- Last successful scout run
    Notes             NVARCHAR(500),
    CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_Keywords UNIQUE (BrandID, NormalizedTerm),
    CONSTRAINT FK_Keywords_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
);
CREATE INDEX IX_Keywords_Active ON Keywords(IsActive, BrandID);
CREATE INDEX IX_Keywords_LastScan ON Keywords(LastScanAt, IsActive);
GO

-- =====================================================
-- 4d. KeywordSearchResults ⭐ NEW — Per-scan top-N output (history)
-- =====================================================
-- One row per (keyword × product × scan). History accumulates so trend lift
-- (rank delta, score delta) can be computed in Phase 2.
CREATE TABLE KeywordSearchResults (
    ResultID          BIGINT PRIMARY KEY IDENTITY(1,1),
    ScanAt            DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    KeywordID         INT NOT NULL,
    BrandID           INT NULL,                          -- denormalized for filter speed
    Platform          NVARCHAR(50) NOT NULL DEFAULT 'ably',
    Rank              INT NOT NULL,                      -- 1..N (final, score-sorted)
    SearchRankOriginal INT NULL,                         -- Position in raw POPULAR-sorted feed
    SearchRankInWindow INT NULL,                         -- Position within rank-from..rank-to slice
    ProductURL        NVARCHAR(500) NOT NULL,
    ProductSno        BIGINT NULL,                       -- Ably product sno
    ProductName       NVARCHAR(500),
    Price             INT,
    DiscountRate      INT NULL,
    Likes             INT NULL,
    BuyingNow         INT NULL,                          -- 구매중 (currently buying)
    ReviewCount       INT NULL,                          -- 리뷰 — Ably weak signal, multi-platform reuse
    ViewCount         INT NULL,                          -- Reserved (not present on Ably)
    Score             FLOAT NOT NULL,
    RawSignals        NVARCHAR(MAX),                     -- JSON: full signal + score breakdown
    CONSTRAINT FK_KSR_Keyword FOREIGN KEY (KeywordID) REFERENCES Keywords(KeywordID),
    CONSTRAINT FK_KSR_Brand   FOREIGN KEY (BrandID)   REFERENCES Brands(BrandID)
);
CREATE INDEX IX_KSR_Keyword_Time ON KeywordSearchResults(KeywordID, ScanAt DESC);
CREATE INDEX IX_KSR_Product_Time ON KeywordSearchResults(ProductURL, ScanAt DESC);
CREATE INDEX IX_KSR_Brand_Time   ON KeywordSearchResults(BrandID, ScanAt DESC);
GO

-- =====================================================
-- 5. SystemLogs — Application logs
-- =====================================================
CREATE TABLE SystemLogs (
    LogID             BIGINT PRIMARY KEY IDENTITY(1,1),
    Timestamp         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    BrandID           INT NULL,                      -- ⭐ NEW: optional brand context
    Level             NVARCHAR(20) NOT NULL,
    Source            NVARCHAR(100),
    Message           NVARCHAR(MAX) NOT NULL,
    Context           NVARCHAR(MAX),
    CONSTRAINT FK_Logs_Brand FOREIGN KEY (BrandID) REFERENCES Brands(BrandID)
);
CREATE INDEX IX_Logs_Timestamp ON SystemLogs(Timestamp DESC);
CREATE INDEX IX_Logs_Level ON SystemLogs(Level, Timestamp DESC);
CREATE INDEX IX_Logs_Brand ON SystemLogs(BrandID, Timestamp DESC);

-- =====================================================
-- 5. Seed data — Real brand info (나무나 + 미누하)
-- =====================================================
-- ⚠️ 사업자등록번호 masking: last 4 digits only (full stored in local file, not DB)

-- Brand F (Women's): 나무나 (NamuNa) — Naver SmartStore Live since 2025-05-26
-- 간이과세자 + 청년창업 세액감면 eligible (age<=34, 수도권과밀억제권역 외)
IF NOT EXISTS (SELECT 1 FROM Brands WHERE BrandCode = 'F_BRAND')
    INSERT INTO Brands (BrandCode, BrandName, TargetGender, CompanyName,
                        BusinessRegNo, TaxType, YouthExempt, BankName,
                        Status, ActiveSince, Notes)
    VALUES ('F_BRAND', N'나무나', 'women', N'나무나',
            N'***-**-****2577', N'간이', 1, NULL,
            'Active', '2025-05-26',
            N'청년창업 100% 세액감면 (조특법 제6조, 5년). 경기도 광주시는 수도권과밀억제권역 외.');

-- Brand M (Men's): 미누하 (Minuha) — Coupang Live since 2025-04-14
-- 일반과세자 (부가세 환급 가능, 매출 세금계산서 발행 의무)
IF NOT EXISTS (SELECT 1 FROM Brands WHERE BrandCode = 'M_BRAND')
    INSERT INTO Brands (BrandCode, BrandName, TargetGender, CompanyName,
                        BusinessRegNo, TaxType, YouthExempt, BankName,
                        Status, ActiveSince, Notes)
    VALUES ('M_BRAND', N'미누하', 'men', N'미누하',
            N'***-**-****0579', N'일반', 0, NULL,
            'Active', '2025-04-14',
            N'일반과세자 — 부가세 환급 가능, 분기/반기 세금계산서 발행.');

-- ---------------------------------------------------------------------------
-- BrandPlatforms — current + planned state (2026-05-01)
-- ---------------------------------------------------------------------------
DECLARE @FBrandID INT = (SELECT BrandID FROM Brands WHERE BrandCode = 'F_BRAND');
DECLARE @MBrandID INT = (SELECT BrandID FROM Brands WHERE BrandCode = 'M_BRAND');

-- F_BRAND (나무나) — SmartStore LIVE, verticals Planned
IF NOT EXISTS (SELECT 1 FROM BrandPlatforms WHERE BrandID = @FBrandID)
    INSERT INTO BrandPlatforms (BrandID, Platform, EntryStatus, LiveSince, PriorityRank, Notes)
    VALUES
        (@FBrandID, 'smartstore', 'Live',    '2025-05-26', 0, N'Naver SmartStore — primary revenue channel'),
        (@FBrandID, 'ably',       'Planned', NULL,          1, N'Vertical pilot — 셀러스 registration first'),
        (@FBrandID, 'brandi',     'Planned', NULL,          2, N'하루배송 potential after Ably stable'),
        (@FBrandID, 'zigzag',     'Planned', NULL,          3, N'직진배송 potential');

-- M_BRAND (미누하) — Coupang + 11번가 LIVE, verticals Planned
IF NOT EXISTS (SELECT 1 FROM BrandPlatforms WHERE BrandID = @MBrandID)
    INSERT INTO BrandPlatforms (BrandID, Platform, EntryStatus, LiveSince, PriorityRank, Notes)
    VALUES
        (@MBrandID, 'coupang',    'Live',    '2025-04-14', 0, N'Coupang — primary revenue channel, 구매대행 model'),
        (@MBrandID, '11st',       'Live',    '2025-04-14', 0, N'11번가 — certificate exists, confirm status'),
        (@MBrandID, 'smartstore', 'Planned', NULL,          1, N'To be registered for Men'),
        (@MBrandID, 'hiver',      'Planned', NULL,          2, N'Vertical pilot for Men — entry after Brand F stabilizes'),
        (@MBrandID, '4910',       'Planned', NULL,          3, N'Second men vertical'),
        (@MBrandID, 'lookpin',    'Planned', NULL,          4, N'Strict entry, SEO-based');

-- =====================================================
-- Phase 2/3 хүснэгтүүд (хойшлуулсан, reference-д орхив)
-- =====================================================
-- CREATE TABLE Orders (... OrderID, BrandID, ...)
-- CREATE TABLE CSMessages (... MessageID, BrandID, ...)
-- CREATE TABLE CoordiLog (...)
-- CREATE TABLE PlanningEvents (...)
-- CREATE TABLE StageTransitions (...)
-- Дэлгэрэнгүй: docs/business-knowledge/09-NEW-ARCHITECTURE-PROPOSAL.md
