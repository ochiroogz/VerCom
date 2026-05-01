# Environment Setup

## 1. System Requirements

- **OS**: Windows 10/11 (Win Task Scheduler)
- **Python**: 3.11+
- **MSSQL**: SQL Server Express 2019+ (local install)
- **MSSQL ODBC Driver**: ODBC Driver 17 or 18 for SQL Server

## 2. Phase 1 Required Libraries

```bash
pip install -r requirements.txt
playwright install chromium
playwright install-deps  # Linux only
```

### Core
- `python-dotenv` — Environment variable management
- `pyodbc` — MSSQL connection
- `pydantic` — DTO validation
- `tenacity` — Retry policy with exponential backoff
- `loguru` — Structured logging

### Browser Automation
- `playwright` — Browser automation
- `patchright` — Undetected Playwright fork (anti-bot)

### Email & Alerts
- `emails` — SMTP email sending

### Phase 2+ Libraries (НЭ хэрэглэх Phase 1-д)
- `anthropic` (Claude Opus copywriting)
- `google-generativeai` (Gemini Vision)
- `streamlit` (dashboard)
- `notion-client` (sync)

## 3. Configuration (`.env`)

```bash
# ===== Database =====
MSSQL_CONNECTION_STRING=Driver={ODBC Driver 17 for SQL Server};Server=localhost;Database=VerCom;Trusted_Connection=yes;TrustServerCertificate=yes;

# ===== Ably =====
ABLY_BEST_URL=https://m.a-bly.com/category/best
ABLY_CATEGORIES=전체,원피스,상의,하의,아우터
ABLY_USERNAME=                          # Optional, login хэрэгтэй болсон үед
ABLY_PASSWORD=

# ===== Browser Automation =====
PLAYWRIGHT_HEADLESS=false               # Эхлээд visible-аар debug
PLAYWRIGHT_USER_DATA_DIR=./browser_data
USE_PATCHRIGHT=true

# ===== Scheduling =====
HOURLY_SCAN_LIMIT=100                   # Best 100
DAILY_SNAPSHOT_TIME=08:00               # Win Task Scheduler-д тохируулна

# ===== Email Alerts =====
EMAIL_ENABLED=true
EMAIL_SMTP_HOST=smtp.gmail.com
EMAIL_SMTP_PORT=587
EMAIL_USERNAME=
EMAIL_PASSWORD=                          # Gmail App Password
EMAIL_TO=

# ===== Runtime =====
LOG_LEVEL=INFO
LOG_DIR=./logs
TIMEZONE=Asia/Seoul

# ===== Phase 2+ (хойшлуулсан) =====
# ANTHROPIC_API_KEY=
# GOOGLE_API_KEY=
# OPENAI_API_KEY=
# SINSANG_USERNAME=
# SINSANG_PASSWORD=
# HIVER_USERNAME=
# HIVER_PASSWORD=
# NOTION_TOKEN=
# CAFE24_MARKETPLUS_USERNAME=
# CAFE24_MARKETPLUS_PASSWORD=
```

## 4. MSSQL Setup

### Install SQL Server Express
1. Download from [Microsoft](https://www.microsoft.com/en-us/sql-server/sql-server-downloads)
2. Choose "Express" edition
3. Install with **mixed authentication**

### Create database
```sql
CREATE DATABASE VerCom COLLATE Korean_Wansung_CI_AS;
```

### Apply schema
```bash
python -m src.db.db_manager init
```

### Test connection
```bash
python -m src.db.db_manager ping
```

## 5. Win Task Scheduler Setup

### Hourly trend scan
- **Trigger**: Every hour
- **Action**: `python -m src.tasks.hourly_trend_scan`
- **Working directory**: `D:\VerticalCom\VerCom`

### Daily ranking snapshot
- **Trigger**: Daily at 08:00 KST
- **Action**: `python -m src.tasks.daily_ranking_snapshot`
- **Working directory**: `D:\VerticalCom\VerCom`

## 6. Verification Checklist

- [ ] Python 3.11+ installed
- [ ] MSSQL Express running
- [ ] ODBC Driver 17/18 installed
- [ ] `requirements.txt` installed
- [ ] `playwright install chromium` done
- [ ] `.env` configured
- [ ] DB schema applied (`python -m src.db.db_manager init`)
- [ ] DB ping works (`python -m src.db.db_manager ping`)
- [ ] Manual TrendHunter test successful
- [ ] Win Task Scheduler tasks added
- [ ] Email alerts tested
