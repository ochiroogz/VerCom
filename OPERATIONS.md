# VerCom — Operations Runbook

**Зорилго:** Server PC дээр ажиллаж буй VerCom Phase 1 automation-ийг хянах,
алдаа засах, хэвийн үргэлжлүүлэх тухай гарын авлага.

---

## 🎯 Systems at a glance

| Компонент | Хаана | Үр дүн |
|---|---|---|
| **Dev laptop** | Таны гар дээр (Cursor + Claude) | Code хөгжүүлэлт, test, Git push |
| **Server PC** | 24/7 работна | TrendHunter hourly + Playwright + log |
| **MSSQL 2022** | Server PC, `211.248.55.136` | `verComDB` DB |
| **GitHub** | Private repo | Single source of truth |

---

## 📋 Daily checks (өглөө 2 минут)

### 1. WTS-д tasks ажиллаж байгаа эсэх шалгах

```powershell
# Server PC-д (RDP эсвэл PowerShell Remoting):
schtasks /Query /TN "VerCom\TrendHunter-Hourly" /FO LIST
```

Харах талбарууд:
- **Status**: `Ready` (дараагийн run-ы цагийг хүлээж байна), `Running` (хаа, хэсэг ажиллаж буй)
- **Last Run Time**: сүүлийн run-ы цаг
- **Last Result**: `0` бол success, `1-2` бол алдаа (логтой шалга)
- **Next Run Time**: ойрын 1 цагийн дотор байх ёстой

### 2. DB-д data оржиж байгаа эсэхийг шалгах

Dev laptop-с SSMS эсвэл sqlcmd-аар `211.248.55.136`-руу холбогдож:

```sql
-- Сүүлийн 24 цагийн активити:
SELECT
    CAST(SnapshotAt AS DATE) AS [Өдөр],
    DATEPART(HOUR, SnapshotAt) AS [Цаг],
    COUNT(*) AS [Snapshots]
FROM RankingSnapshots
WHERE SnapshotAt > DATEADD(DAY, -1, GETUTCDATE())
GROUP BY CAST(SnapshotAt AS DATE), DATEPART(HOUR, SnapshotAt)
ORDER BY 1 DESC, 2 DESC;

-- Гэнэтийн алдаа лог:
SELECT TOP 10 *
  FROM SystemLogs
 WHERE Level IN ('ERROR', 'CRITICAL')
   AND [Timestamp] > DATEADD(DAY, -1, GETUTCDATE())
 ORDER BY LogID DESC;

-- Хэдэн unique бүтээгдэхүүн бүртгэгдсэн?
SELECT COUNT(*) AS products, SUM(CASE WHEN Status='Spotted' THEN 1 ELSE 0 END) AS spotted
  FROM Products;
```

### 3. Disk + log growth шалгах

```powershell
# Log size:
Get-ChildItem C:\VerCom\logs -Recurse |
    Measure-Object -Property Length -Sum |
    ForEach-Object { "Log size: $([Math]::Round($_.Sum/1MB, 1)) MB" }

# Browser cache size (Playwright дадал):
Get-ChildItem C:\VerCom\browser_data -Recurse -ErrorAction SilentlyContinue |
    Measure-Object -Property Length -Sum |
    ForEach-Object { "Browser data: $([Math]::Round($_.Sum/1MB, 1)) MB" }
```

---

## 🧭 Weekly maintenance (Nyam garagt, 10 мин)

### 1. Code шинэчлэх

```powershell
# Server PC-д:
cd C:\VerCom
git pull --ff-only

# Dependency-өөр шинэчлэгдсэн бол:
.\venv\Scripts\pip install -r requirements.txt
```

### 2. Logs rotate

```powershell
# 30+ өдрийн хуучин logs зайлуулах:
Get-ChildItem C:\VerCom\logs -Recurse -File |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } |
    Remove-Item -Force
```

### 3. DB cleanup (хуучин snapshots)

```sql
-- 90+ хоног хуучин snapshots archive эсвэл delete хийх
-- (Current policy: дан өндөр activity-тэй бүтээгдэхүүний data-г хадгалах):

-- Сонирхол байхгүй snapshot-уудыг delete:
DELETE rs
  FROM RankingSnapshots rs
  LEFT JOIN Products p ON rs.ProductURL = p.SourceURL
 WHERE rs.SnapshotAt < DATEADD(DAY, -90, GETUTCDATE())
   AND (p.ProductID IS NULL OR p.Status IN ('Skipped', 'Failed'));

-- Хэмжээ шалгах:
SELECT
    (SELECT COUNT(*) FROM RankingSnapshots) AS total_snapshots,
    (SELECT COUNT(*) FROM Products) AS total_products;
```

### 4. Browser update

Patchright chromium автоматаар шинэчлэхгүй. Сард 1 удаа дахин install:
```powershell
cd C:\VerCom
.\venv\Scripts\patchright.exe install chromium --force
```

---

## 🚨 Alerts

### Email configuration (.env)

```env
EMAIL_ENABLED=true
EMAIL_FROM=vercom-alerts@yourdomain.com
EMAIL_TO=your.email@example.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=vercom-alerts@yourdomain.com
SMTP_PASSWORD=<app-specific-password>
```

Alert-ууд илгээгдэх нөхцөл:
- TrendHunter run-д `CRITICAL` алдаа гарсан
- 2+ цаг шинэ snapshot DB-д оогдоогүй
- Disk space < 10% server-д

---

## 🛠️ Troubleshooting

### Симптом 1: "Last Result" = 2, WTS task failing

```powershell
# Гараар run хийж алдааг харах:
cd C:\VerCom
.\venv\Scripts\python.exe -m src.tasks.hourly_trend_scan

# Эсвэл log-оос:
Get-Content C:\VerCom\logs\hourly_scan.log -Tail 100
```

Түгээмэл шалтгаан:
| Алдаа | Шалтгаан | Шийдэл |
|---|---|---|
| `Ably TODAY API response captured хийгдсэнгүй` | Ably DOM/API өөрчлөгдсөн | Dev laptop-д дахиж discovery script run, scraper update |
| `[08001] Could not open connection to SQL Server` | DB accessibility issue | `sqlcmd -S 211.248.55.136 -U vercom_app -P ...`-аар шалгах |
| `TimeoutError: Page.goto` | Интернет удаан эсвэл Ably slow | Retry auto (tenacity). 3+ удаа давтагдвал network check |
| `chromium executable doesn't exist` | Patchright cache устсан | `patchright install chromium` дахин run |

### Симптом 2: DB-д шинэ data орохоо больсон

```sql
-- Сүүлийн snapshot хэзээ байна:
SELECT TOP 1 SnapshotAt, DATEDIFF(MINUTE, SnapshotAt, GETUTCDATE()) AS minutes_ago
  FROM RankingSnapshots
 ORDER BY SnapshotID DESC;
```

60+ мин байгаа бол:
1. WTS task status шалгах
2. Hourly_scan log checker
3. `sa` эсвэл DB auth issue магадгүй — `SELECT COUNT(*) FROM SystemLogs WHERE Level='ERROR'`

### Симптом 3: Chromium профиль corrupted

```powershell
# Persistent browser data reset (session cookies устгаж дахин эхлэнэ):
Remove-Item C:\VerCom\browser_data -Recurse -Force
```

Ably дахь anti-bot score reset болно. Эхний run илүү ихдэх магадлалтай.

---

## 🔄 Update workflow (dev → server)

```mermaid
┌─────────────┐         ┌──────────┐         ┌──────────────┐
│ Dev Laptop  │  git    │  GitHub  │  git    │  Server PC   │
│ (me + you)  │ ──────► │  private │ ──────► │  (24/7 exec) │
│             │  push   │   repo   │  pull   │              │
└─────────────┘         └──────────┘         └──────────────┘
```

**Typical workflow**:
1. Dev laptop-д код бичих
2. `pytest tests/` → бүх тест pass
3. `git commit -m "..."` + `git push origin main`
4. Server PC:
   ```powershell
   cd C:\VerCom
   git pull --ff-only
   # Зөвхөн requirements өөрчлөгдсөн үед:
   .\venv\Scripts\pip install -r requirements.txt
   ```
5. WTS task-уудыг restart шаардлагагүй (python launch бүрэн sep)

---

## 🔑 Credentials & access

### .env-д хадгалдаг мэдээлэл
- `MSSQL_CONNECTION_STRING` — `vercom_app` user, `verComDB`
- `ABLY_BEST_URL`, `ABLY_CATEGORIES` — Public, sensitive биш
- `BRAND_F_*`, `BRAND_M_*` platform credentials — Phase 2+ орлуулна

### Нууцлалын бодлого
- `.env` нь `.gitignore`-т оржсон ✅
- `docs/business-doc/` нь `.gitignore`-т ✅
- `sa` account нь зөвхөн DBA tasks-д, дэлэг түлхүүртэй vault-д хадгалагдсан
- `vercom_app` нь least-privilege (21 permissions)

### Rotation timeline
| Credential | Frequency | Last rotated |
|---|---|---|
| `sa` password | 90 days | 2026-05-01 (chat exposure rotated) |
| `vercom_app` password | 180 days | 2026-05-01 (initial) |
| GitHub PAT | 90 days | TBD |
| Platform seller passwords | as needed | N/A |

---

## 📞 Escalation

Хэрэв 30 минутаас дээш debug хийгээд шийдэгдэхгүй бол:
1. `git log -10 --oneline` — сүүлийн хэний код өөрчлөлт
2. `SystemLogs`-с `ERROR`+`CRITICAL` mongol улирлын
3. Dev laptop-руу back to debug
4. Last resort: `schtasks /Change /TN "VerCom\TrendHunter-Hourly" /DISABLE` — automation хэсэг зогсоож, live нь боддог

---

## 📊 Health check SQL (Streamlit dashboard-т хэрэглэнэ)

```sql
-- VW_SystemHealth.sql — quick view
CREATE OR ALTER VIEW VW_SystemHealth AS
WITH last_snap AS (
    SELECT TOP 1 SnapshotAt
      FROM RankingSnapshots
     ORDER BY SnapshotID DESC
)
SELECT
    'last_snapshot_age_minutes' AS metric,
    DATEDIFF(MINUTE, (SELECT SnapshotAt FROM last_snap), GETUTCDATE()) AS value
UNION ALL
SELECT
    'products_total',
    COUNT(*) FROM Products
UNION ALL
SELECT
    'snapshots_total',
    COUNT(*) FROM RankingSnapshots
UNION ALL
SELECT
    'errors_last_24h',
    COUNT(*) FROM SystemLogs
     WHERE Level IN ('ERROR','CRITICAL')
       AND [Timestamp] > DATEADD(DAY, -1, GETUTCDATE());
```

---

_Энэ runbook-г одоо (2026-05) бичсэн. Өөрчлөлт оруулбал git commit-тай хөгжүүлэх._
