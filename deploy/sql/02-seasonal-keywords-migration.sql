-- =============================================================================
-- 02-seasonal-keywords-migration.sql
-- SeasonalKeywords + ProductSeasonalTags хүснэгтүүдийг нэмэх migration.
--
-- Prerequisites:
--   - 01-create-app-user.sql-ийг урьд нь run хийсэн (vercom_app бэлэн)
--   - Current DB нь verComDB
--
-- USAGE:
--   sqlcmd -S 211.248.55.136 -U sa -P <new-sa-password> -d verComDB -i deploy\sql\02-seasonal-keywords-migration.sql
--
--   Эсвэл SSMS-ээр нээж run (F5).
--
-- POST-RUN:
--   vercom_app-д SELECT/INSERT/UPDATE эрхийг шинэ 2 хүснэгтэд ч мөн олгоно (script автоматаар хийнэ).
-- =============================================================================

USE verComDB;
GO

SET NOCOUNT ON;
GO

-- =====================================================
-- 1. SeasonalKeywords
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'SeasonalKeywords')
BEGIN
    CREATE TABLE SeasonalKeywords (
        KeywordID         INT PRIMARY KEY IDENTITY(1,1),
        Keyword           NVARCHAR(100) NOT NULL,
        NormalizedKeyword NVARCHAR(100) NOT NULL,
        Season            NVARCHAR(20) NOT NULL,
        Polarity          NVARCHAR(10) NOT NULL,
        Priority          INT NOT NULL DEFAULT 2,
        Category          NVARCHAR(50),
        Source            NVARCHAR(50) NOT NULL DEFAULT 'Manual',
        Notes             NVARCHAR(500),
        IsActive          BIT NOT NULL DEFAULT 1,
        CreatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        UpdatedAt         DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_SeasonalKeywords UNIQUE (NormalizedKeyword, Season, Polarity)
    );
    CREATE INDEX IX_SeasonalKeywords_Season ON SeasonalKeywords(Season, IsActive);
    CREATE INDEX IX_SeasonalKeywords_Polarity ON SeasonalKeywords(Polarity, Season, IsActive);
    PRINT '[OK] Created SeasonalKeywords';
END
ELSE
    PRINT '[SKIP] SeasonalKeywords already exists';
GO

-- =====================================================
-- 2. ProductSeasonalTags
-- =====================================================
IF NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = 'ProductSeasonalTags')
BEGIN
    CREATE TABLE ProductSeasonalTags (
        TagID             BIGINT PRIMARY KEY IDENTITY(1,1),
        ProductURL        NVARCHAR(500) NOT NULL,
        ProductID         INT NULL,
        KeywordID         INT NOT NULL,
        Season            NVARCHAR(20) NOT NULL,
        Polarity          NVARCHAR(10) NOT NULL,
        MatchedText       NVARCHAR(500),
        TaggedAt          DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_SeasonalTags_Keyword FOREIGN KEY (KeywordID) REFERENCES SeasonalKeywords(KeywordID),
        CONSTRAINT UQ_SeasonalTags UNIQUE (ProductURL, KeywordID)
    );
    CREATE INDEX IX_SeasonalTags_ProductURL ON ProductSeasonalTags(ProductURL);
    CREATE INDEX IX_SeasonalTags_ProductID ON ProductSeasonalTags(ProductID);
    CREATE INDEX IX_SeasonalTags_Polarity ON ProductSeasonalTags(Season, Polarity);
    PRINT '[OK] Created ProductSeasonalTags';
END
ELSE
    PRINT '[SKIP] ProductSeasonalTags already exists';
GO

-- =====================================================
-- 3. Grant permissions to vercom_app
-- =====================================================
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    GRANT SELECT, INSERT, UPDATE ON dbo.SeasonalKeywords TO vercom_app;
    GRANT SELECT, INSERT, UPDATE ON dbo.ProductSeasonalTags TO vercom_app;
    PRINT '[GRANT] vercom_app -> SeasonalKeywords, ProductSeasonalTags';
END
GO

-- =====================================================
-- 4. Seed — Summer 2026 keywords (Korean)
-- =====================================================

-- 4a. INCLUDE: Summer-specific items → Highlight as in-season
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Summer' AND Polarity = 'Include') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    -- Top (반팔, 슬리브리스, 크롭 등)
    (N'반팔',       N'반팔',       'Summer', 'Include', 1, 'Top',      'Manual', N'Short sleeve — summer core'),
    (N'민소매',     N'민소매',     'Summer', 'Include', 1, 'Top',      'Manual', N'Sleeveless'),
    (N'슬리브리스', N'슬리브리스', 'Summer', 'Include', 1, 'Top',      'Manual', N'Sleeveless (English)'),
    (N'나시',       N'나시',       'Summer', 'Include', 2, 'Top',      'Manual', N'Tank top'),
    (N'캐미',       N'캐미',       'Summer', 'Include', 2, 'Top',      'Manual', N'Cami'),
    (N'크롭',       N'크롭',       'Summer', 'Include', 2, 'Top',      'Manual', N'Crop top — summer style'),
    (N'러플',       N'러플',       'Summer', 'Include', 3, 'Top',      'Manual', N'Ruffle — spring/summer'),
    (N'블라우스',   N'블라우스',   'Summer', 'Include', 3, 'Top',      'Manual', N'Blouse — lightweight'),

    -- Bottom (반바지, 숏츠, 린넨팬츠)
    (N'반바지',     N'반바지',     'Summer', 'Include', 1, 'Bottom',   'Manual', N'Shorts — summer essential'),
    (N'숏츠',       N'숏츠',       'Summer', 'Include', 1, 'Bottom',   'Manual', N'Shorts (English)'),
    (N'핫팬츠',     N'핫팬츠',     'Summer', 'Include', 2, 'Bottom',   'Manual', N'Hot pants'),
    (N'스커트',     N'스커트',     'Summer', 'Include', 3, 'Bottom',   'Manual', N'Skirt — seasonal all'),
    (N'미니스커트', N'미니스커트', 'Summer', 'Include', 2, 'Bottom',   'Manual', N'Mini skirt — summer'),

    -- Dress / Onepiece
    (N'원피스',     N'원피스',     'Summer', 'Include', 1, 'Dress',    'Manual', N'Dress — major summer category'),
    (N'롱원피스',   N'롱원피스',   'Summer', 'Include', 2, 'Dress',    'Manual', N'Maxi dress'),
    (N'썸머원피스', N'썸머원피스', 'Summer', 'Include', 1, 'Dress',    'Manual', N'Summer dress explicit'),

    -- Material (linen, chiffon, mesh, cool)
    (N'린넨',       N'린넨',       'Summer', 'Include', 1, 'Material', 'Manual', N'Linen — summer fabric'),
    (N'리넨',       N'리넨',       'Summer', 'Include', 1, 'Material', 'Manual', N'Linen alt spelling'),
    (N'쉬폰',       N'쉬폰',       'Summer', 'Include', 2, 'Material', 'Manual', N'Chiffon'),
    (N'메쉬',       N'메쉬',       'Summer', 'Include', 2, 'Material', 'Manual', N'Mesh'),
    (N'시어',       N'시어',       'Summer', 'Include', 3, 'Material', 'Manual', N'Sheer'),
    (N'쿨',         N'쿨',         'Summer', 'Include', 3, 'Material', 'Manual', N'Cool (touch) keyword'),
    (N'아이스',     N'아이스',     'Summer', 'Include', 2, 'Material', 'Manual', N'Ice cooling'),

    -- Explicit season word
    (N'여름',       N'여름',       'Summer', 'Include', 1, 'Other',    'Manual', N'Literal summer'),
    (N'썸머',       N'썸머',       'Summer', 'Include', 2, 'Other',    'Manual', N'Summer (eng)'),

    -- Swim / beach
    (N'수영복',     N'수영복',     'Summer', 'Include', 2, 'Other',    'Manual', N'Swimwear'),
    (N'비치',       N'비치',       'Summer', 'Include', 3, 'Other',    'Manual', N'Beach'),
    (N'래쉬가드',   N'래쉬가드',   'Summer', 'Include', 2, 'Other',    'Manual', N'Rash guard'),
    (N'수영',       N'수영',       'Summer', 'Include', 3, 'Other',    'Manual', N'Swimming');
    PRINT '[SEED] Summer INCLUDE keywords';
END
GO

-- 4b. EXCLUDE: Winter/cold weather items → De-prioritize when in summer
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Summer' AND Polarity = 'Exclude') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    -- Outerwear (winter)
    (N'패딩',       N'패딩',       'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Padding coat — winter only'),
    (N'코트',       N'코트',       'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Coat — fall/winter'),
    (N'다운',       N'다운',       'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Down jacket'),
    (N'무스탕',     N'무스탕',     'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Shearling'),
    (N'양털',       N'양털',       'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Wool fleece'),
    (N'플리스',     N'플리스',     'Summer', 'Exclude', 1, 'Outer',    'Manual', N'Fleece'),

    -- Thick knit / sweater
    (N'니트',       N'니트',       'Summer', 'Exclude', 2, 'Top',      'Manual', N'Knit — typically cold weather (exception: 썸머 니트)'),
    (N'스웨터',     N'스웨터',     'Summer', 'Exclude', 1, 'Top',      'Manual', N'Sweater'),
    (N'가디건',     N'가디건',     'Summer', 'Exclude', 3, 'Outer',    'Manual', N'Cardigan — can be transitional, low priority'),
    (N'후드',       N'후드',       'Summer', 'Exclude', 2, 'Top',      'Manual', N'Hoodie — usually cold'),
    (N'맨투맨',     N'맨투맨',     'Summer', 'Exclude', 2, 'Top',      'Manual', N'Sweatshirt'),

    -- Long sleeves / thick bottoms
    (N'기모',       N'기모',       'Summer', 'Exclude', 1, 'Material', 'Manual', N'Fleece lining'),
    (N'울',         N'울',         'Summer', 'Exclude', 1, 'Material', 'Manual', N'Wool'),
    (N'캐시미어',   N'캐시미어',   'Summer', 'Exclude', 1, 'Material', 'Manual', N'Cashmere'),
    (N'터틀넥',     N'터틀넥',     'Summer', 'Exclude', 1, 'Top',      'Manual', N'Turtleneck'),
    (N'목폴라',     N'목폴라',     'Summer', 'Exclude', 1, 'Top',      'Manual', N'Polo neck'),

    -- Boots / winter accessories
    (N'부츠',       N'부츠',       'Summer', 'Exclude', 2, 'Other',    'Manual', N'Boots'),
    (N'워커',       N'워커',       'Summer', 'Exclude', 2, 'Other',    'Manual', N'Walker boots'),
    (N'어그',       N'어그',       'Summer', 'Exclude', 1, 'Other',    'Manual', N'UGG'),
    (N'목도리',     N'목도리',     'Summer', 'Exclude', 1, 'Accessory','Manual', N'Scarf'),
    (N'장갑',       N'장갑',       'Summer', 'Exclude', 2, 'Accessory','Manual', N'Gloves'),

    -- Explicit cold-season words
    (N'겨울',       N'겨울',       'Summer', 'Exclude', 1, 'Other',    'Manual', N'Literal winter'),
    (N'가을',       N'가을',       'Summer', 'Exclude', 3, 'Other',    'Manual', N'Fall (can be transitional early summer)'),
    (N'윈터',       N'윈터',       'Summer', 'Exclude', 1, 'Other',    'Manual', N'Winter (eng)');
    PRINT '[SEED] Summer EXCLUDE keywords';
END
GO

-- =====================================================
-- 5. Verify
-- =====================================================
PRINT '';
PRINT '===== Seeded keyword summary =====';
SELECT Season, Polarity, Category, COUNT(*) AS count
  FROM SeasonalKeywords
 GROUP BY Season, Polarity, Category
 ORDER BY Season, Polarity, Category;
GO

PRINT '';
PRINT '[DONE] Seasonal keywords migration complete.';
GO
