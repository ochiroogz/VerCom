# CLAUDE.md — VerCom code map

> Энэ файл Claude Code session бүрд автоматаар ачаалагдана. Гол зорилго:
> доор бичсэн зүйлс контекстэд орсон бол нэмэлт `.md` файл уншихгүй ажиллах.
> Дэлгэрэнгүй хэрэгтэй үед доорх pointer-ыг дагаж тус **нэг файл** уншина.

## Project (1 өгүүлбэр)

Корейн loft fashion vertical commerce-ийн **AI brain**. Phase 1 MVP: `TrendHunter`
(Ably Best 100 цаг тутам scrape) + `RankingMonitor` (өдөрт нэг velocity tag) +
MSSQL time-series. Multi-brand (`F_BRAND` = 나무나 / `M_BRAND` = 미누하).

## Stack

- Python 3.11+ · Playwright + **patchright** · MSSQL Express (local) · Win Task Scheduler
- LLM (Phase 2+): Claude Opus 4.7, Gemini Vision · Voyage embeddings
- Logging: `loguru` (НЕ `print`) · DB write: `tenacity` retry · DTO: `pydantic`

## Code map (та юу хайхад аль файлд харах вэ)

| Хэрэгцээ | Файл |
|---|---|
| DB CRUD, schema migration, singleton | [src/db/db_manager.py](src/db/db_manager.py) |
| **Keyword search → top-20 scout (Phase 1 active)** | [src/agents/ably_keyword_scout.py](src/agents/ably_keyword_scout.py) |
| Hourly Ably trend scan (secondary) | [src/agents/trend_hunter.py](src/agents/trend_hunter.py) |
| Daily ranking + velocity (agent) | [src/agents/ranking_monitor.py](src/agents/ranking_monitor.py) |
| Sourcing brand/detail/sale exclusion | [src/agents/sourcing_filter.py](src/agents/sourcing_filter.py) |
| Naver keyword miner | [src/agents/naver_keyword_miner.py](src/agents/naver_keyword_miner.py) |
| Daily morning brief composer | [src/agents/morning_brief.py](src/agents/morning_brief.py) |
| Ably scraper (TODAY feed + keyword search + detail enrich) | [src/tools/platforms/ably_scraper.py](src/tools/platforms/ably_scraper.py) |
| Naver scraper (search ranking) | [src/tools/platforms/naver_scraper.py](src/tools/platforms/naver_scraper.py) |
| Naver Datalab keyword trends | [src/tools/platforms/naver_datalab.py](src/tools/platforms/naver_datalab.py) |
| Email alerts (SMTP) | [src/tools/integrations/email_sender.py](src/tools/integrations/email_sender.py) |
| Patchright + Korean locale stealth | [src/utils/stealth.py](src/utils/stealth.py) |
| Loguru config | [src/utils/logging.py](src/utils/logging.py) |
| Business rules engine (60+ rules) | [src/knowledge/rules.py](src/knowledge/rules.py) |
| Brand context loader (`F_BRAND`/`M_BRAND`) | [src/knowledge/brands.py](src/knowledge/brands.py) |
| Brand-specific assets | [src/knowledge/brand_assets.py](src/knowledge/brand_assets.py) |
| Seasonal filter (off-season tag/skip) | [src/knowledge/seasonal.py](src/knowledge/seasonal.py) |
| Win Task Scheduler entry-points | `src/tasks/*.py` (нэг файл = нэг scheduled job) |
| MSSQL DDL + collation + indexes | [DATABASE_SCHEMA.sql](DATABASE_SCHEMA.sql) |
| .env template (multi-brand) | [.env.example](.env.example) |

`tests/` нь `pytest` + agent-/scraper-н хувьд unit + smoke. CI байхгүй —
local run.

## Common commands

```powershell
# Setup
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
patchright install chromium

# DB (idempotent)
python -m src.db.db_manager init
python -m src.db.db_manager ping

# Agents (manual)
python -m src.agents.ably_keyword_scout --keyword "원피스" --dry-run            # Phase 1 demo
python -m src.agents.ably_keyword_scout --brand F_BRAND --top 20               # full DB-driven run
python -m src.agents.ably_keyword_scout --keyword "셔츠" --no-detail            # smoke (skip detail clicks)
python -m src.agents.trend_hunter --limit 30 --no-email
python -m src.agents.ranking_monitor --no-email
python -m src.agents.sourcing_filter --dry-run

# Keyword seeding (one-off / when adding new terms)
python -m scripts.seed_keywords                                               # from config/naver_keywords.txt
python -m scripts.seed_keywords --brand F_BRAND --add "원피스" --add "셔츠"

# Scheduler entry-points (Win Task Scheduler-аас дуудна)
python -m src.tasks.ably_keyword_scout       # Phase 1 — recommended every 4-6h
python -m src.tasks.hourly_trend_scan
python -m src.tasks.daily_ranking_snapshot
python -m src.tasks.daily_morning_brief
python -m src.tasks.naver_keyword_scan

# Tests
python -m pytest tests/ -v
```

## Conventions

- **PEP 604** (`X | None`), `slots=True` dataclass, `match` syntax.
- Public функц type-hint + 1-мөр docstring (Mongolian / Korean OK).
- `loguru` only — `print()` болон bare `logging` ашиглахгүй.
- DB write бүрд `tenacity` exponential backoff (`db_manager`-т helper байна).
- Шинэ scraper → `src/tools/platforms/` · шинэ agent → `src/agents/` + `src/tasks/`.
- Selector-ыг хатуу string-ээр agent-д бичихгүй — scraper module-д төвлөрүүл.
- DB scope бүрд `BrandID` шүүлтүүр (multi-brand). Default brand `.env`-ийн `DEFAULT_BRAND` (одоо `F_BRAND`).

## Phase status

- **Phase 1** (active, 2026-05-02 pivot): **AblyKeywordScout** — DB keyword бүрээр Ably search, rank 100-300 window, top 20 хадгалах. TrendHunter (Best 100) нь secondary болсон.
- **Phase 1.5** (current focus): SourcingFilter live, PriceProgressionAdvisor + PenaltyGuard pending.
- **Phase 2+** (хойшлогдсон): Naver Datalab keyword auto-refresh, Sinsang visual match, CopywriterAI, Cafe24/EzAdmin, multi-platform scrapers.

### AblyKeywordScout pipeline (high-level)
```
keywords from DB (Keywords table, brand-scoped or global)
   │
   ▼ scrape_search(keyword, target=300, sort=POPULAR, server-side price filter)
   │
   ▼ window slice items[100:300]              ← skip top (saturated, no white-space)
   │
   ▼ Stage 1: RuleEngine.sourcing_pass        ← brand/logo/printing exclude
   │
   ▼ even-sample to detail_limit (=100)
   │
   ▼ fetch_detail loop (1-tab, page.go_back)  ← like + 구매중 + review
   │
   ▼ score = 0.40·log10(1+like) + 0.30·log10(1+buying) + 0.20·rank_inv + 0.10·discount
   │
   ▼ top 20 → KeywordSearchResults (history for trend lift)
```
Window + weights `.env`-аар override-тэй. `view` Ably-д алга → жин redistribute хийсэн. `review_count` хадгалагдана (multi-platform reuse).

## Don'ts (одоо хэрэглэхгүй / битгий нэм)

- ❌ **CrewAI / LangGraph** — sequential pipeline дээр overkill.
- ❌ **Browser Use SDK / Google Antigravity** — Playwright-аас илүү ашиггүй.
- ❌ Phase 2+ libs (`anthropic`, `google-generativeai`, `streamlit`, `notion-client`)-ыг **import хийхгүй** идэвхтэй pipeline-д. Зөвхөн Phase 2 task оноогдсон үед нэм.
- ❌ `data/`, `browser_data/`, `logs/`, `docs/business-doc/` — бүгд git-ээс хасагдсан, эдгээр доторх том файлуудыг grep/glob-т ачаалах хэрэггүй.
- ❌ Captcha solver Phase 1-д **байхгүй** — block гарвал `PLAYWRIGHT_HEADLESS=false` болгож гар аар нэг удаа нэвтэр.
- ❌ Schema-д хувирал — DDL хийхдээ DATABASE_SCHEMA.sql-ыг тэр чигт нь засаж `db_manager init`-ээр idempotent re-apply хийнэ. Шинэ migration файл бичих хэрэггүй (Phase 1 small).

## Decision shortcuts (locked, ROADMAP §Locked Decisions)

- **D1**: Email **disabled** — alert нь `logs/` + `SystemLogs` table-аар л явна.
- **D6**: EzAdmin integration — 40-50 захиалга/өдөр-т хүртэл хойшлогдсон.
- **D8/D9**: Multi-brand schema эхнээсээ, **나무나 (F_BRAND) pilot first**.
- **Гадны секретийг chat-д бүү бич**. `.env` зөвхөн локалаар.

## Doc index — гүн контекст хэрэгтэй үед нэг л файл нээ

| Хэрэгцээ | Файл |
|---|---|
| Бизнес мэдлэгийн ground truth (10+ файл) | [docs/business-knowledge/](docs/business-knowledge/) |
| Бизнес дүрэм каталог (RuleEngine source) | [docs/business-knowledge/11-BUSINESS-RULES-DB.md](docs/business-knowledge/11-BUSINESS-RULES-DB.md) |
| Multi-brand архитектур | [docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md](docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md) |
| Active sprint, M-gate, locked decisions | [ROADMAP.md](ROADMAP.md) |
| Future-phase detail (Phase 2A+) | [docs/roadmap-archive.md](docs/roadmap-archive.md) |
| Agent interface + decision logic | [AGENTS.md](AGENTS.md) |
| Module diagram + data flow | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Phase scope, tech-pick reasons | [PRD.md](PRD.md) |
| Server runbook, daily/weekly checks | [OPERATIONS.md](OPERATIONS.md) |
| MSSQL/Python/Playwright setup | [ENVIRONMENT.md](ENVIRONMENT.md) |
| Anti-bot rules summary | README.md §Anti-Bot |

## Repo гадуурх

- `D:\VerticalCom\VerCom\.git` — private GitHub-руу push (ганц remote).
- `MSSQL` — server PC дээр `211.248.55.136`, dev laptop-аас `verComDB`-руу холбогдоно.
- Server PC дээр Win Task Scheduler hourly + daily ажиллана; dev laptop зөвхөн код бичилт.
