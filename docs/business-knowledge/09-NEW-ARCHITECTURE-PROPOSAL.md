# 09 — Шинэ архитектурын санал + PRD comparison

> Энэ файл нь **PRD-г шинэчлэх suggestion-уудыг** агуулна. Танаас approve авсны дараа PRD.md, ARCHITECTURE.md, AGENTS.md-д merge хийнэ.

---

## 📊 PRD vs Reality Gap Analysis

| # | Анхны PRD-д юу гэсэн | Бодит шаардлага | Шийдэл |
|---|----------------------|------------------|--------|
| 1 | "Ably-аас trend татаж Sinsang-ээс sourcing хийнэ" | **7 платформ** (Ably + Hiver + Lookpin + 4910 + Smart Store + Brandi + Zigzag) | TrendHunter-ыг multi-platform болгоно |
| 2 | "Gravity browser ашиглана" | Gravity = Antigravity = AI IDE, **production runtime биш** | Playwright + patchright |
| 3 | "CrewAI-аар multi-agent orchestrate" | Sequential pipeline → CrewAI хэрэггүй | Plain Python + Win Task Scheduler |
| 4 | "Ably-руу шууд upload хийнэ" | Cafe24 MarketPlus аль хэдийнээ шийдсэн | Зөвхөн draft generation, MarketPlus integration |
| 5 | "Order management" | EzAdmin аль хэдийнээ шийдсэн | EzAdmin CSV import → AI brain layer |
| 6 | (mention байхгүй) | **사입삼촌** physical human node | KakaoTalk template draft layer |
| 7 | (mention байхгүй) | **Stage transition** logic (Sinsang → China) | StageTransitionDecider agent |
| 8 | (mention байхгүй) | **Coordi/coordi traffic** layer | CoordiDesigner agent |
| 9 | (mention байхгүй) | **Ranking time-series tracking** | RankingMonitor agent |
| 10 | (mention байхгүй) | **2-size trick** for inventory | StageDecider дотор encode |

---

## 🎨 Шинэ системийн Mermaid диаграм

```mermaid
graph TB
    subgraph "External Data Sources"
        ABLY[Ably Best 100]
        HIVER[Hiver Best 100]
        LOOKPIN[Lookpin Best 100]
        K4910[4910 Best 100]
        SINSANG[신상마켓 Search]
        CHINA[1688/Taobao]
    end

    subgraph "VerCom AI Brain"
        TH[TrendHunter Agent<br/>Hourly]
        SP[SourcingPro Agent<br/>On Trigger]
        CW[CopywriterAI Agent<br/>On Trigger]
        CD[CoordiDesigner Agent<br/>Daily]
        RM[RankingMonitor Agent<br/>Daily 8AM]
        STD[StageTransitionDecider<br/>Daily 9AM]
        PO[PriceOptimizer<br/>Weekly]
        AM[AlertManager<br/>Real-time]
    end

    subgraph "Storage"
        DB[(MSSQL<br/>Single source<br/>of truth)]
    end

    subgraph "External Tools (No-Build)"
        EZ[EzAdmin<br/>Order mgmt]
        CMP[Cafe24 MarketPlus<br/>Listing dist]
        KT[KakaoTalk<br/>사입삼촌]
        TPL[3PL]
    end

    subgraph "Human Interfaces"
        DASH[Streamlit Dashboard]
        NOTION[Notion Sync]
        EMAIL[Email Alerts]
    end

    ABLY --> TH
    HIVER --> TH
    LOOKPIN --> TH
    K4910 --> TH
    
    TH -->|Trend SKU| SP
    SINSANG --> SP
    CHINA --> SP
    
    SP -->|Approved sourcing| CW
    CW -->|Korean copy + HTML| DB
    CW -->|Draft listing| CMP
    
    DB --> CD
    CD -->|Coordi posts| CMP
    
    DB --> RM
    RM -->|Daily snapshots| DB
    
    DB --> STD
    STD -->|Restock signal| KT
    STD -->|China sourcing trigger| SP
    
    DB --> PO
    PO -->|Price suggestion| CMP
    
    DB --> AM
    AM --> EMAIL
    AM --> NOTION
    
    EZ -->|Order CSV import| DB
    DB --> DASH
```

---

## 🏗 Шинэ файлын бүтэц (proposed)

```
VerCom/
├── src/
│   ├── agents/                     # ⭐ Bizsness logic-ийн гол хэсэг
│   │   ├── trend_hunter.py
│   │   ├── sourcing_pro.py
│   │   ├── copywriter_ai.py
│   │   ├── coordi_designer.py
│   │   ├── ranking_monitor.py
│   │   ├── stage_transition_decider.py
│   │   ├── price_optimizer.py
│   │   ├── cs_responder.py
│   │   └── alert_manager.py
│   │
│   ├── tools/                       # ⭐ Browser automation, API tools
│   │   ├── platforms/
│   │   │   ├── ably_scraper.py
│   │   │   ├── hiver_scraper.py
│   │   │   ├── lookpin_scraper.py
│   │   │   ├── k4910_scraper.py
│   │   │   └── smart_store_scraper.py
│   │   ├── sourcing/
│   │   │   ├── sinsang_search.py
│   │   │   ├── china_1688.py
│   │   │   └── visual_matcher.py
│   │   ├── integrations/
│   │   │   ├── ezadmin_importer.py
│   │   │   ├── cafe24_marketplus.py
│   │   │   ├── notion_sync.py
│   │   │   └── email_sender.py
│   │   └── llm/
│   │       ├── claude_opus.py
│   │       ├── gemini_pro.py
│   │       ├── gemini_flash.py
│   │       └── gpt_5.py
│   │
│   ├── db/
│   │   ├── db_manager.py            # ✅ Бэлэн
│   │   └── schema_migrations/
│   │       ├── 001_initial.sql
│   │       ├── 002_ranking_snapshots.sql
│   │       ├── 003_coordi_log.sql
│   │       └── 004_planning_events.sql
│   │
│   ├── tasks/                       # Scheduled task entry points
│   │   ├── hourly_trend_scan.py
│   │   ├── daily_ranking_snapshot.py
│   │   ├── daily_stage_transition.py
│   │   └── weekly_price_optimization.py
│   │
│   ├── dashboard/                   # Streamlit UI
│   │   └── app.py
│   │
│   └── utils/
│       ├── logging.py               # loguru config
│       ├── retry.py                 # tenacity helpers
│       └── stealth.py               # Playwright stealth setup
│
├── docs/
│   ├── PRD.md                       # 🔄 Шинэчлэх
│   ├── ARCHITECTURE.md              # 🔄 Шинэчлэх
│   ├── AGENTS.md                    # 🔄 Шинэчлэх
│   ├── DATABASE_SCHEMA.sql          # 🔄 Өргөтгөх
│   ├── ENVIRONMENT.md               # 🔄 Шинэчлэх
│   └── business-knowledge/          # ✅ Шинэ — бүх Notion judgment
│       ├── 00-OVERVIEW.md
│       ├── 01-BUSINESS-MODEL.md
│       ├── 02-SOURCING-PIPELINE.md
│       ├── 03-PLATFORM-MATRIX.md
│       ├── 04-INVENTORY-RISK-MODEL.md
│       ├── 05-TOP-EXPOSURE-PLAYBOOK.md
│       ├── 06-EXISTING-TOOLS.md
│       ├── 07-REVENUE-TIERS.md
│       ├── 08-AI-AUTOMATION-OPPORTUNITIES.md
│       └── 09-NEW-ARCHITECTURE-PROPOSAL.md  ⭐ (энэ файл)
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
│
├── logs/
├── .env.example                     # 🔄 Өргөтгөх
├── requirements.txt                 # 🔄 Шинэчлэх (CrewAI хасах, Playwright нэмэх)
└── README.md
```

---

## 🗄 Database Schema-ийн өргөтгөл

```sql
-- Шинэ хүснэгтүүд:

CREATE TABLE RankingSnapshots (
    Id BIGINT IDENTITY PRIMARY KEY,
    SnapshotDate DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    Platform NVARCHAR(50) NOT NULL,    -- 'ably', 'hiver', 'lookpin', etc.
    Category NVARCHAR(100),
    Position INT NOT NULL,
    ProductUrl NVARCHAR(500) NOT NULL,
    ProductName NVARCHAR(500),
    Price INT,
    SellerName NVARCHAR(200),
    INDEX IX_Snapshots_Date_Platform (SnapshotDate DESC, Platform)
);

CREATE TABLE CoordiLog (
    Id BIGINT IDENTITY PRIMARY KEY,
    PostedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    Platform NVARCHAR(50) NOT NULL,
    CoordiId NVARCHAR(100),
    CaptionText NVARCHAR(MAX),
    TaggedSkuIds NVARCHAR(MAX),  -- JSON
    Status NVARCHAR(20),         -- 'pending', 'posted', 'failed'
    INDEX IX_Coordi_Platform_Date (Platform, PostedAt DESC)
);

CREATE TABLE PlanningEvents (
    Id BIGINT IDENTITY PRIMARY KEY,
    Platform NVARCHAR(50) NOT NULL,
    EventName NVARCHAR(200),
    DeadlineAt DATETIME2,
    SellerBurden INT,
    BannerType NVARCHAR(50),  -- 'main', 'sub', 'top'
    AppliedAt DATETIME2,
    Status NVARCHAR(20),       -- 'spotted', 'applied', 'approved', 'rejected'
    INDEX IX_PlanEvents_Deadline (DeadlineAt)
);

CREATE TABLE StageTransitions (
    Id BIGINT IDENTITY PRIMARY KEY,
    ProductId BIGINT NOT NULL,
    FromStage INT,
    ToStage INT,
    Reason NVARCHAR(500),
    DecidedAt DATETIME2 DEFAULT SYSUTCDATETIME(),
    DecidedBy NVARCHAR(50),    -- 'auto' or username
    FOREIGN KEY (ProductId) REFERENCES Products(Id)
);

-- Products хүснэгтэд нэмэх:
ALTER TABLE Products ADD 
    CurrentStage INT DEFAULT 1,
    HeroProductScore FLOAT,
    LastStageChangeAt DATETIME2;
```

---

## 📦 requirements.txt шинэчлэлт

```python
# REMOVE:
# crewai
# crewai-tools
# gravity-sdk

# UPDATE:
playwright>=1.50
patchright>=0.0.6           # anti-bot Playwright fork
pyodbc>=5.1
python-dotenv>=1.0
tenacity>=8.2
loguru>=0.7
pydantic>=2.5

# ADD:
anthropic>=0.40             # Claude Opus
google-generativeai>=0.8    # Gemini Pro/Flash
openai>=1.50                # GPT-5
streamlit>=1.32             # Dashboard
notion-client>=2.2          # Notion sync
pandas>=2.2                 # CSV import (EzAdmin)
schedule>=1.2               # In-process backup scheduler
emails>=0.6                 # Email alerts
pytest>=8.0                 # Testing
pytest-asyncio>=0.23
```

---

## 🔐 .env.example шинэчлэлт

```bash
# ===== Database =====
MSSQL_CONNECTION_STRING=Driver={ODBC Driver 17 for SQL Server};Server=localhost;Database=VerCom;Trusted_Connection=yes;

# ===== LLM Providers =====
ANTHROPIC_API_KEY=sk-ant-xxx          # Claude Opus 4.7
GOOGLE_API_KEY=xxx                     # Gemini Pro/Flash (Google AI Studio - free tier)
OPENAI_API_KEY=sk-xxx                  # GPT-5.5 (optional)

# Default models per task
LLM_COPYWRITER=claude-opus-4-7
LLM_VISION=gemini-1.5-pro
LLM_BULK_ANALYSIS=gemini-1.5-flash
LLM_DECISION=gpt-5.5

# ===== Platform Credentials (encrypted local) =====
ABLY_USERNAME=
ABLY_PASSWORD=
HIVER_USERNAME=
HIVER_PASSWORD=
LOOKPIN_USERNAME=
LOOKPIN_PASSWORD=
K4910_USERNAME=
K4910_PASSWORD=
SINSANG_USERNAME=
SINSANG_PASSWORD=
SMART_STORE_USERNAME=
SMART_STORE_PASSWORD=

# ===== External Services =====
EZADMIN_EXPORT_DIR=C:/Users/User/EzAdminExports
CAFE24_MARKETPLUS_USERNAME=
CAFE24_MARKETPLUS_PASSWORD=

NOTION_TOKEN=secret_xxx
NOTION_DASHBOARD_PAGE_ID=

EMAIL_SMTP_HOST=smtp.gmail.com
EMAIL_SMTP_PORT=587
EMAIL_USERNAME=
EMAIL_PASSWORD=
EMAIL_TO=

# ===== Browser automation =====
PLAYWRIGHT_HEADLESS=true
PLAYWRIGHT_USER_DATA_DIR=./browser_data
USE_PATCHRIGHT=true                    # anti-bot

# ===== Runtime =====
LOG_LEVEL=INFO
LOG_DIR=./logs
TIMEZONE=Asia/Seoul
```
