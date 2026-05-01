-- =============================================================================
-- 03-seasonal-keywords-spring-fall.sql
-- SeasonalKeywords хүснэгтэд Spring + Fall seed оруулна. Idempotent.
--
-- Background:
--   Анхны Summer seed (02-seasonal-keywords-migration.sql)-ийн дараа бусад
--   улирлуудад зориулсан хэрэгтэй keywords. Зорилго:
--     - Spring (3-4 сар): transitional outer, light knit, 봄 감성
--     - Fall (9-10 сар):  long-sleeve, transitional outer, 가을 감성
--
-- USAGE:
--   sqlcmd -S 211.248.55.136 -U sa -P <pwd> -d verComDB -i 03-...sql
-- =============================================================================

USE verComDB;
GO

SET NOCOUNT ON;
GO

-- =====================================================
-- SPRING — Include
-- =====================================================
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Spring' AND Polarity = 'Include') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    -- Literal spring
    (N'봄',        N'봄',        'Spring', 'Include', 1, 'Other',    'Manual', N'Literal spring'),
    (N'스프링',    N'스프링',    'Spring', 'Include', 2, 'Other',    'Manual', N'Spring (English loan)'),
    (N'봄신상',    N'봄신상',    'Spring', 'Include', 1, 'Other',    'Manual', N'Spring new arrival'),

    -- Transitional outerwear (bomber, trench, light jacket)
    (N'트렌치',    N'트렌치',    'Spring', 'Include', 1, 'Outer',    'Manual', N'Trench coat — spring icon'),
    (N'바람막이',  N'바람막이',  'Spring', 'Include', 1, 'Outer',    'Manual', N'Windbreaker'),
    (N'경량',      N'경량',      'Spring', 'Include', 2, 'Outer',    'Manual', N'Lightweight'),
    (N'자켓',      N'자켓',      'Spring', 'Include', 3, 'Outer',    'Manual', N'Jacket — often spring/fall'),
    (N'데님자켓',  N'데님자켓',  'Spring', 'Include', 2, 'Outer',    'Manual', N'Denim jacket'),
    (N'블레이저',  N'블레이저',  'Spring', 'Include', 2, 'Outer',    'Manual', N'Blazer'),

    -- Light top/bottom
    (N'얇은',      N'얇은',      'Spring', 'Include', 2, 'Material', 'Manual', N'Thin — material qualifier'),
    (N'얇은니트',  N'얇은니트',  'Spring', 'Include', 1, 'Top',      'Manual', N'Thin knit (spring)'),
    (N'봄가디건',  N'봄가디건',  'Spring', 'Include', 1, 'Outer',    'Manual', N'Spring cardigan'),
    (N'긴팔',      N'긴팔',      'Spring', 'Include', 3, 'Top',      'Manual', N'Long sleeve — mostly spring/fall'),
    (N'7부',       N'7부',       'Spring', 'Include', 2, 'Top',      'Manual', N'3/4 sleeve'),

    -- Seasonal aesthetic
    (N'파스텔',    N'파스텔',    'Spring', 'Include', 2, 'Other',    'Manual', N'Pastel color'),
    (N'플라워',    N'플라워',    'Spring', 'Include', 2, 'Other',    'Manual', N'Floral'),
    (N'체크',      N'체크',      'Spring', 'Include', 3, 'Other',    'Manual', N'Check pattern — mild spring'),

    -- Rain/spring weather
    (N'레인코트',  N'레인코트',  'Spring', 'Include', 2, 'Outer',    'Manual', N'Raincoat');
    PRINT '[SEED] Spring INCLUDE';
END
GO

-- =====================================================
-- SPRING — Exclude (deep-winter items that sellers sometimes leave up)
-- =====================================================
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Spring' AND Polarity = 'Exclude') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    (N'패딩',     N'패딩',     'Spring', 'Exclude', 1, 'Outer',    'Manual', N'Padding — winter only'),
    (N'다운',     N'다운',     'Spring', 'Exclude', 1, 'Outer',    'Manual', N'Down jacket'),
    (N'무스탕',   N'무스탕',   'Spring', 'Exclude', 1, 'Outer',    'Manual', N'Shearling'),
    (N'기모',     N'기모',     'Spring', 'Exclude', 1, 'Material', 'Manual', N'Fleece lining'),
    (N'두꺼운',   N'두꺼운',   'Spring', 'Exclude', 2, 'Material', 'Manual', N'Thick — late winter holdover'),
    (N'겨울',     N'겨울',     'Spring', 'Exclude', 1, 'Other',    'Manual', N'Literal winter'),
    (N'어그',     N'어그',     'Spring', 'Exclude', 1, 'Other',    'Manual', N'UGG boots'),
    (N'목도리',   N'목도리',   'Spring', 'Exclude', 2, 'Accessory','Manual', N'Scarf');
    PRINT '[SEED] Spring EXCLUDE';
END
GO

-- =====================================================
-- FALL — Include
-- =====================================================
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Fall' AND Polarity = 'Include') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    -- Literal
    (N'가을',     N'가을',     'Fall', 'Include', 1, 'Other',    'Manual', N'Literal fall'),
    (N'가을신상', N'가을신상', 'Fall', 'Include', 1, 'Other',    'Manual', N'Fall new arrival'),
    (N'어텀',     N'어텀',     'Fall', 'Include', 2, 'Other',    'Manual', N'Autumn (English loan)'),

    -- Outerwear (fall layers)
    (N'트렌치',   N'트렌치',   'Fall', 'Include', 1, 'Outer',    'Manual', N'Trench — fall classic'),
    (N'자켓',     N'자켓',     'Fall', 'Include', 2, 'Outer',    'Manual', N'Jacket'),
    (N'블레이저', N'블레이저', 'Fall', 'Include', 2, 'Outer',    'Manual', N'Blazer'),
    (N'가디건',   N'가디건',   'Fall', 'Include', 2, 'Outer',    'Manual', N'Cardigan — fall-friendly'),
    (N'카디건',   N'카디건',   'Fall', 'Include', 2, 'Outer',    'Manual', N'Cardigan alt spelling'),
    (N'니트',     N'니트',     'Fall', 'Include', 2, 'Top',      'Manual', N'Knit — fall layering'),
    (N'스웨터',   N'스웨터',   'Fall', 'Include', 2, 'Top',      'Manual', N'Sweater'),

    -- Long sleeves / transitional
    (N'긴팔',     N'긴팔',     'Fall', 'Include', 1, 'Top',      'Manual', N'Long sleeve'),
    (N'기모',     N'기모',     'Fall', 'Include', 2, 'Material', 'Manual', N'Fleece lining — late fall'),
    (N'롱슬리브', N'롱슬리브', 'Fall', 'Include', 2, 'Top',      'Manual', N'Long sleeve (English)'),
    (N'맨투맨',   N'맨투맨',   'Fall', 'Include', 2, 'Top',      'Manual', N'Sweatshirt'),
    (N'후드',     N'후드',     'Fall', 'Include', 2, 'Top',      'Manual', N'Hoodie'),

    -- Bottom
    (N'슬랙스',   N'슬랙스',   'Fall', 'Include', 2, 'Bottom',   'Manual', N'Slacks — office fall'),
    (N'부츠컷',   N'부츠컷',   'Fall', 'Include', 2, 'Bottom',   'Manual', N'Bootcut pants'),

    -- Aesthetic
    (N'체크',     N'체크',     'Fall', 'Include', 2, 'Other',    'Manual', N'Check pattern — classic fall'),
    (N'코듀로이', N'코듀로이', 'Fall', 'Include', 1, 'Material', 'Manual', N'Corduroy'),
    (N'스웨이드', N'스웨이드', 'Fall', 'Include', 2, 'Material', 'Manual', N'Suede');
    PRINT '[SEED] Fall INCLUDE';
END
GO

-- =====================================================
-- FALL — Exclude (deep summer items)
-- =====================================================
IF (SELECT COUNT(*) FROM SeasonalKeywords WHERE Season = 'Fall' AND Polarity = 'Exclude') = 0
BEGIN
    INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source, Notes) VALUES
    (N'반팔',     N'반팔',     'Fall', 'Exclude', 2, 'Top',      'Manual', N'Short sleeve — off-season by late Sep'),
    (N'민소매',   N'민소매',   'Fall', 'Exclude', 1, 'Top',      'Manual', N'Sleeveless'),
    (N'반바지',   N'반바지',   'Fall', 'Exclude', 1, 'Bottom',   'Manual', N'Shorts'),
    (N'숏츠',     N'숏츠',     'Fall', 'Exclude', 1, 'Bottom',   'Manual', N'Shorts'),
    (N'린넨',     N'린넨',     'Fall', 'Exclude', 2, 'Material', 'Manual', N'Linen — pure summer'),
    (N'수영복',   N'수영복',   'Fall', 'Exclude', 1, 'Other',    'Manual', N'Swimwear'),
    (N'비치',     N'비치',     'Fall', 'Exclude', 2, 'Other',    'Manual', N'Beach'),
    (N'여름',     N'여름',     'Fall', 'Exclude', 1, 'Other',    'Manual', N'Literal summer');
    PRINT '[SEED] Fall EXCLUDE';
END
GO

-- =====================================================
-- Verify
-- =====================================================
PRINT '';
PRINT '===== Current keyword breakdown =====';
SELECT Season, Polarity, COUNT(*) AS n
  FROM SeasonalKeywords
 GROUP BY Season, Polarity
 ORDER BY Season, Polarity;
GO

PRINT '[DONE] Spring + Fall seed migration.';
GO
