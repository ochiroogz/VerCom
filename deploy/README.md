# VerCom Server Deployment

Windows Server 2019/2022 PC-д VerCom-ийг deploy хийх step-by-step заавар.

---

## 📋 Prerequisites (server PC дээр)

- Windows Server 2019/2022 (эсвэл Windows 10/11 Pro)
- Admin эрх (initial bootstrap-д хэрэгтэй)
- Internet access (чуулыг suulgahad)
- Minimum 8 GB RAM, 40 GB free disk
- GitHub private repo URL + Personal Access Token

---

## 🚀 Deploy алхмууд (эхний удаад)

### Алхам 1: Bootstrap server dependencies

Admin PowerShell-д:
```powershell
cd C:\VerCom-deploy  # эсвэл deploy scripts-аа авсан хавтас
Set-ExecutionPolicy -Scope Process Bypass -Force
.\01-server-bootstrap.ps1
```

Энэ нь:
- Chocolatey
- Git, Python 3.12
- ODBC Driver 18
- SQL Server 2022 Express (заавал — хэрэв server-т өөр DB бэлэн бол `-SkipSqlServer`)
- SSMS (optional — `-SkipSsms` бол skip хийнэ)

Хугацаа: ~15-25 мин (SQL Server install-аас хамаарна).

**⚠️ Бид 211.248.55.136-руу remote connect хийж байгаа тохиолдолд**:
```powershell
.\01-server-bootstrap.ps1 -SkipSqlServer -SkipSsms
```

### Алхам 2: Repo clone + Python venv

Admin эрх хэрэггүй, ямар ч user-аар:
```powershell
# PAT-г env var-т тавь:
$env:GITHUB_PAT = 'ghp_xxxxxxxxxxxxxxxxxxxxxxxx'

cd C:\VerCom-deploy
.\02-clone-and-venv.ps1 -RepoUrl 'https://github.com/YOUR_USER/VerCom.git'
```

Default `C:\VerCom`-д clone хийнэ. Өөр хавтас бол `-InstallDir D:\Projects\VerCom`.

### Алхам 3: `.env` тохируулах

```powershell
notepad C:\VerCom\.env
```

Заавал бөглөх field-үүд:
- `MSSQL_CONNECTION_STRING` (with vercom_app credentials)
- `ABLY_BEST_URL=https://m.a-bly.com/`
- `ABLY_CATEGORIES=전체`
- `BRAND_F_NAME=나무나`, `BRAND_M_NAME=미누하`

Phase 1-д эдгээр **optional** (үндсэн TrendHunter ажиллуулахад хангалттай):
- Email SMTP
- Platform seller credentials (Coupang/SmartStore etc.)

### Алхам 4: DB verify + schema apply

```powershell
.\03-db-verify.ps1
```

Idempotent — хэрэв schema бий бол skip хийнэ. Таны DB хоосон бол `Brands`, `BrandPlatforms`, `Products`, `ProductContent`, `RankingSnapshots`, `SystemLogs` хүснэгтүүдийг үүсгээд 2 brand + 10 platform seed оруулна.

### Алхам 5: Playwright + Chromium

```powershell
.\04-playwright-install.ps1
```

Full chromium (~220 MB download). Тестийн headless browser launch хийж баталгаажуулна.

### Алхам 6: Windows Task Scheduler (WTS) register

Admin PowerShell-д:
```powershell
.\05-wts-register.ps1
```

Register хийх tasks:
| Name | Schedule |
|---|---|
| `VerCom\TrendHunter-Hourly` | Every hour, 30 min timeout |
| `VerCom\DailySnapshot` | 00:05 daily |

User SID автоматаар detect хийнэ. SYSTEM account-тай ажиллуулмаар бол:
```powershell
.\05-wts-register.ps1 -RunAsUser SYSTEM
```

### Алхам 7: Manual trigger + verify

```powershell
# Гараар нэг удаа run:
schtasks /Run /TN "VerCom\TrendHunter-Hourly"

# 30 сек дараа log check:
Get-Content C:\VerCom\logs\hourly_scan.log -Tail 20

# DB check (dev laptop-ээс):
# SELECT COUNT(*) FROM Products WHERE UpdatedAt > DATEADD(MINUTE, -5, GETUTCDATE())
```

Амжилттай бол 10-20 шинэ product + 10-20 snapshot орно.

---

## 🔄 Weekly update workflow

```powershell
cd C:\VerCom\deploy
.\99-update.ps1
```

Энэ нь:
- Git pull
- Зөвхөн requirements.txt hash өөрчлөгдсөн бол pip install
- 67 unit тест run хийж regression check

---

## 🗑️ Uninstall

```powershell
# 1. Disable WTS tasks
.\05-wts-register.ps1 -Remove

# 2. Стоп running processes (хэрэв байгаа бол)
Get-Process python | Stop-Process -Force

# 3. Remove install directory
Remove-Item C:\VerCom -Recurse -Force
```

DB data-г цэвэрлэхгүй — SSMS-ээр `DROP DATABASE verComDB`.

---

## 🆘 Troubleshooting

Алдаатай тохиолдолд `../OPERATIONS.md`-с harah.

---

## 📁 Directory structure on server

```
C:\VerCom\
├── .env                    # Credentials (gitignored)
├── venv\                   # Python venv (gitignored)
├── browser_data\           # Playwright persistent profile (gitignored)
├── logs\                   # Runtime logs (rotated weekly)
├── src\                    # Source code
├── scripts\                # CLI scripts (apply_schema, etc.)
├── deploy\                 # ← These files
├── DATABASE_SCHEMA.sql
├── requirements.txt
└── README.md
```
