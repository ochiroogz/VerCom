# System Architecture (Phase 1 MVP)

## 1. High-level Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                  WINDOWS TASK SCHEDULER                          │
│  - Hourly:  python -m src.tasks.hourly_trend_scan               │
│  - Daily:   python -m src.tasks.daily_ranking_snapshot          │
└─────────────────────┬───────────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  ORCHESTRATION LAYER (src/tasks/)                                │
│  Plain Python entry-points → no CrewAI, no LangGraph             │
└─────────────────────┬───────────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  AGENTS LAYER (src/agents/)                                      │
│  - TrendHunter (Ably Best 100 scraping + new entrant detection) │
│  - RankingMonitor (own SKU position tracking + velocity calc)   │
└──────────┬──────────────────────────────────┬───────────────────┘
           ▼                                   ▼
┌─────────────────────────┐       ┌──────────────────────────────┐
│  TOOLS LAYER            │       │  DB LAYER (src/db/)          │
│  (src/tools/)           │       │  - db_manager.py (singleton) │
│  - platforms/           │       │  - schema_migrations/        │
│      ably_scraper.py    │       │  - DTOs (Pydantic)           │
│  - integrations/        │       └──────────┬───────────────────┘
│      email_sender.py    │                  │
└─────────────────────────┘                  ▼
                               ┌──────────────────────────────────┐
                               │  MSSQL DATABASE (local)          │
                               │  - Products                      │
                               │  - ProductContent                │
                               │  - RankingSnapshots ⭐NEW         │
                               │  - SystemLogs                    │
                               └──────────────────────────────────┘
```

## 2. Folder Structure

```
VerCom/
├── src/
│   ├── __init__.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── trend_hunter.py
│   │   └── ranking_monitor.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── platforms/
│   │   │   ├── __init__.py
│   │   │   └── ably_scraper.py
│   │   └── integrations/
│   │       ├── __init__.py
│   │       └── email_sender.py
│   ├── db/
│   │   ├── __init__.py
│   │   ├── db_manager.py            # ✅ Бэлэн
│   │   └── schema_migrations/
│   │       ├── 001_initial.sql
│   │       └── 002_ranking_snapshots.sql
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── hourly_trend_scan.py     # Win Task Scheduler entry
│   │   └── daily_ranking_snapshot.py
│   └── utils/
│       ├── __init__.py
│       ├── logging.py               # loguru config
│       ├── retry.py                 # tenacity helpers
│       └── stealth.py               # Playwright stealth setup
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── AGENTS.md
│   ├── DATABASE_SCHEMA.sql
│   ├── ENVIRONMENT.md
│   └── business-knowledge/          # ⭐ Бизнесийн шийдвэрийн ground truth
│       ├── 00-OVERVIEW.md
│       ├── 01-BUSINESS-MODEL.md
│       ├── ... (10 файл)
│       └── 09-NEW-ARCHITECTURE-PROPOSAL.md
├── tests/
│   ├── unit/
│   └── integration/
├── logs/
├── browser_data/                    # Playwright user data persistence
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## 3. Data Flow

### Hourly: Trend Scan
```
1. Win Task Scheduler triggers `python -m src.tasks.hourly_trend_scan`
2. TrendHunter agent launches Playwright (patchright)
3. Navigate to Ably Best 100 → scroll-load all items
4. For each item: extract (name, price, image, position, seller)
5. Insert into RankingSnapshots
6. UPSERT into Products (status='Spotted' if new)
7. Log to SystemLogs + loguru file
8. Browser cleanup
```

### Daily: Ranking Snapshot
```
1. Win Task Scheduler triggers daily 8AM
2. RankingMonitor agent launches Playwright
3. Query DB: SELECT * FROM Products WHERE Status IN ('Listed', 'Tracking')
4. For each: search Ably with the product URL → find current position
5. Insert into RankingSnapshots
6. Calculate velocity (delta from yesterday/7-day-ago)
7. If big drop → trigger email alert
8. Browser cleanup + summary log
```

## 4. Stealth & Anti-Bot Strategy

| Layer | Technique |
|---|---|
| Browser | patchright (undetected Chromium) |
| User data | Persistent `./browser_data/` profile |
| Headers | Korean `Accept-Language: ko-KR,ko;q=0.9,en;q=0.8` |
| Timing | Random delays 1-3s between actions |
| Mouse | Human-like scroll, no jumping |
| IP | Local IP first; rotate to proxy if blocked |
| Captcha | Email alert → manual intervention |

## 5. Error Handling

- **Network errors** → tenacity exponential retry (3 attempts)
- **DB connection errors** → singleton reconnect with backoff
- **Captcha detected** → save HTML, email alert, exit gracefully
- **Schema parsing errors** → save raw HTML to disk, log + continue
- **Critical errors** → email alert + Notion sync

## 6. Future Phases (Reference)

- **Phase 2**: SourcingPro, CopywriterAI, StageDecider, multi-platform
- **Phase 3**: Cafe24/EzAdmin integration, Coordi Designer, Streamlit dashboard

(Дэлгэрэнгүй: `docs/business-knowledge/09-NEW-ARCHITECTURE-PROPOSAL.md`)
