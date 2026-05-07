# CLAUDE.md — VerCom code map (slim)

> Session entrypoint. **Энэ файл бүх chat-д автомат орно** тул дотор чухал
> shortcut-ууд + үлдсэнийг pointer-аар үлдээв. Гүн контекст хэрэгтэй үед
> доорх "Doc index"-аас **нэг л файл** уншина.

## Project (1 өгүүлбэр)

Корейн loft fashion vertical commerce-ийн **AI brain**. Phase 1 active —
**AblyKeywordScout** (DB keyword бүрээр Ably search → rank 100-300 window-аас
top 20 хадгалах) + secondary `TrendHunter` (Best 100). Multi-brand
(`F_BRAND` = 나무나 / `M_BRAND` = 미누하).

## Stack

Python 3.11+ · Playwright + **patchright** · MSSQL Express (remote
`211.248.55.136`) · Win Task Scheduler. Logging `loguru` (НЕ `print`),
DB write `tenacity` retry, DTO `pydantic`. LLM (Phase 2+) idle.

## Phase status

- **Active**: AblyKeywordScout (`src/agents/ably_keyword_scout.py`)
- **Secondary**: TrendHunter (Best 100 hourly) — scheduler-т бүртгээгүй
- **Pending**: SourcingFilter chain (P1.5a), PriceAdvisor, PenaltyGuard
- **Hold**: Phase 2A+ (Decision layer, Sinsang, Cafe24, Streamlit)

### AblyKeywordScout pipeline

```
keywords from DB (Keywords, brand-scoped or global)
   ▼ scrape_search(keyword, target=300, sort=POPULAR, server-side price filter)
   ▼ window slice items[100:300]              ← skip top (saturated)
   ▼ Stage 1: RuleEngine.sourcing_pass        ← brand/logo/printing exclude
   ▼ even-sample to detail_limit (=100)
   ▼ fetch_detail loop (1-tab, page.go_back)  ← 찜 / 구매중 / 리뷰
   ▼ score = 0.40·log10(1+like) + 0.30·log10(1+buying) + 0.20·rank_inv + 0.10·discount
   ▼ top 20 → KeywordSearchResults
```
Window + weights `.env`-ээр override-тэй. Like/buying тоо нь search card-д
байхгүй — fetch_detail-аас л ирнэ. Search response-ын component
`type.item_list = "THREE_COL_GOODS_LIST"`-ийг таних логик
`AblyScraper._is_goods_component()`-д төвлөрсөн.

## Code map (юу хайхад аль файлд харах вэ)

| Хэрэгцээ | Файл |
|---|---|
| **Active agent** (Phase 1) | `src/agents/ably_keyword_scout.py` |
| Ably scraper (search + detail) | `src/tools/platforms/ably_scraper.py` |
| Trend hunter (secondary) | `src/agents/trend_hunter.py` |
| Daily ranking velocity | `src/agents/ranking_monitor.py` |
| Sourcing pre-filter | `src/agents/sourcing_filter.py` |
| Naver keyword miner | `src/agents/naver_keyword_miner.py` |
| Morning brief composer | `src/agents/morning_brief.py` |
| DB CRUD + schema apply | `src/db/db_manager.py` |
| Brand context loader | `src/knowledge/brands.py` |
| RuleEngine (60+ rules) | `src/knowledge/rules.py` |
| Seasonal filter | `src/knowledge/seasonal.py` |
| Patchright stealth | `src/utils/stealth.py` |
| Loguru config | `src/utils/logging.py` |
| Email alerts (currently disabled) | `src/tools/integrations/email_sender.py` |
| Win Task Scheduler entry-points | `src/tasks/*.py` (нэг файл = нэг scheduled job) |

## Common commands

```powershell
# Ably scout (Phase 1 active)
python -m src.agents.ably_keyword_scout --keyword "원피스" --no-detail --dry-run
python -m src.agents.ably_keyword_scout --brand F_BRAND --top 20
python -m src.tasks.ably_keyword_scout            # scheduler entry, every 4-6h

# Cloudflare unlock (interactive, гар аар нэг удаа)
python -m src.tasks.ably_unlock

# Keyword seeding
python -m scripts.seed_keywords                                   # config/naver_keywords.txt
python -m scripts.seed_keywords --brand F_BRAND --add "원피스"

# DB
python -m src.db.db_manager init                                  # idempotent (sa user only)
python -m src.db.db_manager ping
```

Бусад command (TrendHunter, RankingMonitor, scheduler-уудыг) →
[`README.md` §Common Commands](./README.md#-common-commands).

## Conventions

- PEP 604 (`X | None`), `slots=True` dataclass, `match` syntax.
- Public функц type-hint + 1-мөр docstring (Mongolian / Korean OK).
- `loguru` only — `print()` болон bare `logging` ашиглахгүй.
- DB write бүрд `tenacity` exponential backoff (`db_manager` helper).
- Scraper селектор / API URL pattern зөвхөн `src/tools/platforms/`-д
  төвлөрсөн — agent-д hardcode хийхгүй.
- DB scope бүрд `BrandID` шүүлтүүр. Default brand `.env DEFAULT_BRAND`
  (одоо `F_BRAND`).

## Don'ts

- ❌ CrewAI / LangGraph / Browser-Use SDK — sequential pipeline-д overkill.
- ❌ Phase 2+ libs (`anthropic`, `google-generativeai`, `streamlit`,
  `notion-client`)-ыг идэвхтэй pipeline-д import хийхгүй.
- ❌ Captcha solver Phase 1-д **байхгүй** — block гарвал
  `PLAYWRIGHT_HEADLESS=false`-аар нэг удаа гар аар нэвтэр.
- ❌ Schema migration шинэ файл бичихгүй — `DATABASE_SCHEMA.sql`-ыг
  idempotent re-apply.
- ❌ `data/`, `browser_data/`, `logs/`, `docs/business-doc/`,
  `docs/dev-notes/*.json` — `.cursorignore`-д орсон, эдгээрийг grep/glob-т
  ачаалахгүй.

## Locked decisions (товч)

| # | Шийдэл | Утга |
|---|---|---|
| D1 | Email **disabled** | `EMAIL_ENABLED=false`, alert зөвхөн `logs/` + `SystemLogs` |
| D6 | EzAdmin integration | 40-50 захиалга/өдөр болтол хойшлогдсон |
| D8/D9 | Multi-brand | 나무나 (F_BRAND) pilot first |
| **dev** | **Tests disabled** | `tests/` → `tests.disabled/`, pytest collect-only mode |

Бүх locked decision → [`ROADMAP.md` §Locked Decisions](./ROADMAP.md#-locked-decisions-2026-05-01).

## Doc index — гүн контекст хэрэгтэй үед нэг л файл нээ

| Хэрэгцээ | Файл |
|---|---|
| Active sprint, M-gate, locked decisions | [`ROADMAP.md`](./ROADMAP.md) |
| Setup commands + agent CLI | [`README.md`](./README.md) |
| Бизнес мэдлэгийн ground truth | `docs/business-knowledge/` (10 файл) |
| Бизнес дүрэм каталог (RuleEngine source) | `docs/business-knowledge/11-BUSINESS-RULES-DB.md` |
| Multi-brand архитектур | `docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md` |
| Future-phase detail (Phase 2A+) | `docs/roadmap-archive.md` (cursorignored) |
| Agent interface spec (Phase 1.5+) | `docs/archive/AGENTS.md` (cursorignored) |
| Module diagram | [`ARCHITECTURE.md`](./ARCHITECTURE.md) |
| Phase scope, tech-pick reasons | [`PRD.md`](./PRD.md) |
| Server runbook | [`OPERATIONS.md`](./OPERATIONS.md) |
| MSSQL/Python/Playwright setup | [`ENVIRONMENT.md`](./ENVIRONMENT.md) |

## Repo гадуурх

- Git private GitHub remote (single).
- MSSQL — server PC `211.248.55.136`, dev laptop-аас `verComDB`.
- Win Task Scheduler hourly + daily server PC-д ажиллана; dev laptop зөвхөн
  код бичилт.
