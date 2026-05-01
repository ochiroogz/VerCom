-- =============================================================================
-- 01-create-app-user.sql
-- VerCom app-д зориулсан least-privilege SQL user үүсгэх.
--
-- Зорилго:
--   `sa` (full sysadmin)-ийг орлуулах. Application-ийн DB access-ыг зөвхөн
--   шаардлагатай table-ууд, үйлдлүүдээр хязгаарлах.
--
-- USAGE:
--   1. SSMS эсвэл sqlcmd-аар `master` DB-д холбогдоно (SA эрхээр)
--   2. Доорх 3 @variable-ыг таны тохиргоогоор орлуулна:
--        @AppUser       = 'vercom_app'
--        @AppPassword   = '<шинэ strong password, Vault-аар управ-лах>'
--   3. Бүхэлд нь execute (F5)
--   4. .env файл-г шинэ credentials-тай update хийнэ
--   5. `sa` password-ыг SSMS → Security → Logins-аас rotate
--
-- SAFETY:
--   Idempotent — re-run хийж болно, exists бол skip хийнэ.
-- =============================================================================

USE master;
GO

-- CONFIG — энд тохируулна ---------------------------------------------------
DECLARE @AppUser        NVARCHAR(50)   = N'vercom_app';
DECLARE @AppPassword    NVARCHAR(200)  = N'CHANGE_ME_TO_A_LONG_RANDOM_STRING!';
DECLARE @DbName         NVARCHAR(100)  = N'verComDB';
-- ---------------------------------------------------------------------------

-- 1. Server-level login үүсгэх
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = @AppUser)
BEGIN
    DECLARE @sqlCreateLogin NVARCHAR(MAX) = N'
        CREATE LOGIN ' + QUOTENAME(@AppUser) + N'
        WITH PASSWORD = N''' + REPLACE(@AppPassword, '''', '''''') + N''',
             CHECK_POLICY = ON,
             CHECK_EXPIRATION = OFF,
             DEFAULT_DATABASE = ' + QUOTENAME(@DbName) + N';';
    EXEC sp_executesql @sqlCreateLogin;
    PRINT '[OK] Login ' + @AppUser + ' үүсгэв.';
END
ELSE
BEGIN
    PRINT '[SKIP] Login ' + @AppUser + ' аль хэдийн бий.';
END
GO

-- Database-рүү нэвтрэх
DECLARE @AppUser NVARCHAR(50) = N'vercom_app';
DECLARE @DbName  NVARCHAR(100) = N'verComDB';

DECLARE @useSql NVARCHAR(MAX) = N'USE ' + QUOTENAME(@DbName) + N';';
EXEC sp_executesql @useSql;
GO

USE verComDB;
GO

-- 2. Database user үүсгэх (login-тэй холбоно)
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'vercom_app')
BEGIN
    CREATE USER vercom_app FOR LOGIN vercom_app;
    PRINT '[OK] DB user vercom_app үүсгэв.';
END
ELSE
BEGIN
    PRINT '[SKIP] DB user vercom_app бий.';
END
GO

-- 3. Эрх олгох (least-privilege)
--    VerCom-ийн 6 table-д SELECT, INSERT, UPDATE эрх.
--    DELETE эрхгүй (safety — DB-г бүрэн clear хийх боломжгүй болно).
--    DDL эрхгүй (schema change app-аар хийгдэхгүй).

DECLARE @tables TABLE (name NVARCHAR(100));
INSERT INTO @tables VALUES
    ('Brands'), ('BrandPlatforms'),
    ('Products'), ('ProductContent'),
    ('RankingSnapshots'), ('SystemLogs');

DECLARE @tname NVARCHAR(100);
DECLARE @sql   NVARCHAR(MAX);
DECLARE tc CURSOR LOCAL FOR SELECT name FROM @tables;
OPEN tc;
FETCH NEXT FROM tc INTO @tname;
WHILE @@FETCH_STATUS = 0
BEGIN
    SET @sql = N'GRANT SELECT, INSERT, UPDATE ON dbo.' + QUOTENAME(@tname) + N' TO vercom_app;';
    EXEC sp_executesql @sql;
    PRINT '[GRANT] SELECT/INSERT/UPDATE ON ' + @tname;
    FETCH NEXT FROM tc INTO @tname;
END
CLOSE tc;
DEALLOCATE tc;
GO

-- 4. SystemLogs table-д DELETE эрх (хуучин log-уудыг purge хийх)
GRANT DELETE ON dbo.SystemLogs TO vercom_app;
PRINT '[GRANT] DELETE ON SystemLogs (log rotation)';
GO

-- 5. Identity values-д INSERT хийх эрх
--    (OUTPUT INSERTED clause-ийг ашигладаг тул)
GRANT INSERT ON SCHEMA::dbo TO vercom_app;
GO

-- 6. Success check — permissions list
PRINT '---';
PRINT '[VERIFY] vercom_app-ийн permissions:';

SELECT p.permission_name, o.name AS object_name, p.state_desc
  FROM sys.database_permissions p
  JOIN sys.objects o ON p.major_id = o.object_id
  JOIN sys.database_principals dp ON p.grantee_principal_id = dp.principal_id
 WHERE dp.name = 'vercom_app'
 ORDER BY object_name, permission_name;
GO

PRINT '';
PRINT '==================================================';
PRINT '[DONE] vercom_app user үүссэн & эрхтэй болсон.';
PRINT '';
PRINT 'Дараах алхмууд:';
PRINT '  1. .env файлд UID=vercom_app;PWD=<your-new-password> болгон шинэчилнэ';
PRINT '  2. `sa` login-ий password-ыг rotate хийнэ (SSMS → Security → Logins → sa → Password)';
PRINT '  3. Connection test хийнэ: python scripts/apply_schema.py';
PRINT '==================================================';
GO
