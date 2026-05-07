# CLAUDE.md — VerCom code map (slim)

> Session entrypoint. **Энэ файл бүх chat-д автомат орно** тул дотор чухал
> shortcut-ууд + үлдсэнийг pointer-аар үлдээв. Гүн контекст хэрэгтэй үед
> доорх "Doc index"-аас **нэг л файл** уншина.

## Project (1 өгүүлбэр)

Корейн loft fashion vertical commerce-ийн **AI brain**. Phase 1 + 1.5b +
**Phase 2A.0 KnowledgeGate skeleton** delivered — **AblyKeywordScout**
(DB keyword бүрээр Ably search → top 20) + **PriceAdvisor**
(KeywordSearchResults → ProductDecisions, **proxy cost**) +
**KnowledgeGate** (бүх sourcing+pricing rule strict pass-all-rules →
WeeklyWinners) + **MorningBrief** (vw_ProductTrend Top rising/sinking +
new entrants). Multi-brand (`F_BRAND` = 나무나 / `M_BRAND` = 미누하).
**Server schedule deploy paused** — Sinsang lookup automation хараахан
байхгүй учир cost зөвхөн proxy. Sinsang lookup нэмэхэд WeeklyWinners
бодит cost-той winner болж, server WTS register лохд бэлэн (D11+D13).

## ⚠️ Critical direction note (2026-05-07 evening clarification, D13)

**Sourcing direction = DEMAND-FIRST + AUTOMATED SINSANG LOOKUP** (the
original `08-AI-AUTOMATION-OPPORTUNITIES.md` design). User-ийн confirmed
pipeline:

```
1. Ably keyword search → top 20 (history accumulates per scan)        ✅ DONE
2. For each KSR row → automated Sinsang.search_by_name_or_image()    ❌ MISSING
3. If found in Sinsang → real wholesale_cost                          ❌ MISSING
4. KnowledgeGate.evaluate(real_cost) → all rules → PASS|REJECT        ✅ logic ready
5. WeeklyWinners.PASS = "Ably trending + Sinsang-sourceable + rules"  ✅ schema 80%
6. Run every 4h, accumulate weekly → expect 1-2 winners/week          ✅ WTS infra ready
```

**Earlier mis-pivot (corrected)**: I previously labeled KnowledgeGate as
"deprecated" and proposed a supply-first WholesaleScraper abstraction.
That was wrong. The user's actual missing piece is **automated Sinsang
lookup per KSR row** — not a direction change. KnowledgeGate naming +
architecture stays.

**Implication for built code:**
- `KnowledgeGate` (`src/agents/knowledge_gate.py`) — KEEP the name + the
  pipeline. Just upgrade the cost source: when Sinsang match exists, use
  `SinsangProduct.wholesale_cost`; fallback to `retail × 0.20` proxy
  only if Sinsang has no match yet (so historical KSR rows still produce
  diagnostic output).
- `WeeklyWinners` table — reuse schema; migration v2 adds Sinsang lookup
  columns: `SinsangSno`, `SinsangProductURL`, `SinsangCost`,
  `SinsangMatchedAt`, `SinsangMatchConfidence`, `CostSource`
  ('sinsang_real' | 'proxy_ratio'). Earlier 23 demo rows (proxy cost) →
  truncate so the table stores only real-cost evaluations.
- `RuleEngine.cost_ratio_gate` / `market_deviation_gate` / `season_gate`
  + sourcing exclusion predicates — used as-is.
- **Next sprint (in new chat)** = Phase 2A.0-B = **SinsangSearcher
  agent** + WeeklyWinners migration v2 + KnowledgeGate cost source
  upgrade. See ROADMAP.md §Phase 2A.0-B.

## Stack

Python 3.11+ · Playwright + **patchright** · MSSQL Express (remote
`211.248.55.136`) · Win Task Scheduler. Logging `loguru` (НЕ `print`),
DB write `tenacity` retry, DTO `pydantic`. LLM (Phase 2+) idle.

## Phase status

- **Active (code-ready, not yet on server)**:
  - AblyKeywordScout (`src/agents/ably_keyword_scout.py`) — keyword scout
    + Cloudflare cooldown (SystemLogs `cloudflare_blocked` CRITICAL гарвал
    `ABLY_BLOCK_COOLDOWN_HOURS` дотор skip) + persistent profile
    pre-warm (`AblyScraper.pre_warm()`) — `src/utils/scout_health.py`-аас
    block detect.
  - PriceAdvisor (`src/agents/price_advisor.py`) — `latest_keyword_top_n`-аас
    top N → cost = retail × `PRICE_COST_RATIO` (Sinsang proxy) →
    `RuleEngine.suggest_price_step` → `ProductDecisions` хүснэгт.
    Idempotent (`UQ_PD_ScoutResult_Source` + pre-check).
  - **KnowledgeGate** (`src/agents/knowledge_gate.py`, P2A.0) — strict
    pass-all-rules gate: `sourcing.exclude.brand` + `exclude.detailed` +
    `cost_ratio` + `season_match` + `pricing.market_deviation` +
    `min_low_cost` + `stuck_at_2x`. Output → `WeeklyWinners` (PASS =
    winner candidate). Idempotent (`UQ_WW_ScoutResult_Source`). **Cost
    source is currently proxy** (`retail × PRICE_COST_RATIO`); Phase
    2A.0-B sprint upgrades to real Sinsang lookup per KSR row.
  - MorningBrief (`src/agents/morning_brief.py`) — `vw_ProductTrend`-аас
    Top rising / Top sinking + new keyword entrants section.
- **Secondary**: TrendHunter (Best 100 hourly) — scheduler-т бүртгээгүй,
  AblyKeywordScout идэвхтэй болсноор demoted.
- **Done as v1**: SourcingFilter (Spotted → Candidate, `Products` table
  scope; KeywordSearchResults pipeline-д хараахан холбоогүй —
  KnowledgeGate-аар superseded).
- **Pending (Phase 2A.0-B — Sinsang Lookup Pipeline, the REAL missing
  piece)**:
  - `SinsangScraper` (Patchright stealth like AblyScraper, login-based —
    requires `BRAND_F_SINSANG_USERNAME/PASSWORD` env vars)
  - `SinsangSearcher` agent (per KSR row → Korean keyword extraction →
    Sinsang search → match scoring → save SinsangMatch row)
  - `SinsangCatalog` table (cached lookups: SinsangSno, ProductURL,
    Title, WholesaleCost, ImageURL, Tags, IsOnSale, ScrapedAt)
  - `WeeklyWinners` migration v2: add SinsangSno/SinsangCost/CostSource
  - `KnowledgeGate.run()` upgrade: read Sinsang cost when matched,
    fallback to proxy when not yet matched
  - `src/tasks/sinsang_search_pass.py` scheduler (every 4h, after scout)
- **Pending (lower priority)**: PenaltyGuard skeleton (P1.5c),
  `review_winners` CLI (P2A0.9), MorningBrief WeeklyWinner section
  (P2A0.8).
- **Hold**: Original Phase 2A.1 decision layer (StageTransitionDecider,
  TagAutoManager, CSTemplateResponder), Cafe24, Streamlit. Server WTS
  register hold (D11) — Phase 2A.0-B (Sinsang Lookup Pipeline) шинэ
  context-д барих хүртэл.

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
| **PriceAdvisor** (Phase 1.5b) | `src/agents/price_advisor.py` |
| **KnowledgeGate** (Phase 2A.0) | `src/agents/knowledge_gate.py` |
| Ably scraper (search + detail + pre_warm) | `src/tools/platforms/ably_scraper.py` |
| Trend hunter (secondary) | `src/agents/trend_hunter.py` |
| Daily ranking velocity | `src/agents/ranking_monitor.py` |
| Sourcing pre-filter (`Products` scope) | `src/agents/sourcing_filter.py` |
| Naver keyword miner | `src/agents/naver_keyword_miner.py` |
| Morning brief composer (trend-aware) | `src/agents/morning_brief.py` |
| DB CRUD + schema apply | `src/db/db_manager.py` |
| ProductDecisions migration | `scripts/price_advisor_migration.sql` |
| WeeklyWinners migration (P2A.0) | `scripts/knowledge_gate_migration.sql` |
| Brand context loader | `src/knowledge/brands.py` |
| RuleEngine (60+ rules) | `src/knowledge/rules.py` |
| Seasonal filter | `src/knowledge/seasonal.py` |
| Cloudflare block detect / cooldown | `src/utils/scout_health.py` |
| Patchright stealth | `src/utils/stealth.py` |
| Loguru config | `src/utils/logging.py` |
| Email alerts (currently disabled) | `src/tools/integrations/email_sender.py` |
| Win Task Scheduler entry-points | `src/tasks/*.py` (нэг файл = нэг scheduled job) |
| WTS XML templates + register script | `deploy/tasks/*.xml.template` + `deploy/05-wts-register.ps1` |

## Common commands

```powershell
# Ably scout (Phase 1 active)
python -m src.agents.ably_keyword_scout --keyword "원피스" --no-detail --dry-run
python -m src.agents.ably_keyword_scout --brand F_BRAND --top 20
python -m src.tasks.ably_keyword_scout            # scheduler entry, every 4h
                                                   # (cooldown + pre-warm, idempotent)

# PriceAdvisor (Phase 1.5b)
python -m src.agents.price_advisor --brand F_BRAND --top 20 --dry-run
python -m src.agents.price_advisor --brand F_BRAND --top 20    # writes ProductDecisions
python -m src.tasks.daily_price_advisor                          # scheduler entry, daily 08:15

# KnowledgeGate / WeeklyWinner Ranker (Phase 2A.0)
python -m src.agents.knowledge_gate --brand F_BRAND --top 20 --dry-run
python -m src.agents.knowledge_gate --brand F_BRAND --top 20  # writes WeeklyWinners
python -m src.tasks.weekly_winner_ranker                         # scheduler entry (HOLD)
sqlcmd -S 211.248.55.136 -U sa -P %MSSQL_SA_PASSWORD% -d verComDB -i scripts\knowledge_gate_migration.sql

# Morning brief (trend-aware: Top rising / sinking / new entrants)
python -m src.agents.morning_brief --brand F_BRAND --hours 24
python -m src.tasks.daily_morning_brief                          # scheduler entry, daily 09:30

# Cloudflare unlock (interactive, гар аар нэг удаа)
python -m src.tasks.ably_unlock

# Keyword seeding
python -m scripts.seed_keywords                                   # config/naver_keywords.txt
python -m scripts.seed_keywords --brand F_BRAND --add "원피스"

# DB
python -m src.db.db_manager init                                  # idempotent (sa user only)
python -m src.db.db_manager ping
sqlcmd -S 211.248.55.136 -U sa -P %MSSQL_SA_PASSWORD% -d verComDB -i scripts\price_advisor_migration.sql

# Verification (one-shot scripts, safe to keep)
python -m scripts.verify_price_decisions                          # ProductDecisions sanity
python -m scripts.verify_weekly_winners                           # WeeklyWinners sanity
python -m scripts.verify_task_xml                                 # WTS XML structural check

# WTS register (server PC only — currently HOLD until KnowledgeGate verified)
.\deploy\05-wts-register.ps1 -InstallDir D:\VerticalCom\VerCom    # Admin PS, dry-run capable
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
| **D11** | **Sinsang lookup gate** (2026-05-07) | `PRICE_COST_RATIO=0.20` нь зөвхөн **proxy** — KnowledgeGate-ийн PASS row нь "хэрвээ Sinsang-д ийм cost-аар олдвол winner" гэсэн hypothesis-тэй. Server WTS register + sourcing trigger хийхгүй — Phase 2A.0-B-аас Sinsang lookup автоматжуулж бодит cost-той winner үүсгэх хүртэл. |
| **D12** | **Quality > quantity** (2026-05-07) | Долоо хоногт **1-2 winner ч хангалттай**. WeeklyWinner = "бүх knowledge rule-ыг бодит cost-оор pass хийсэн" strict gate. Винтэй маш ховор тул 4h cadence-аар долоо хоног дамжуулж accumulate хийнэ. |
| **D13** | **Direction A confirmed** (2026-05-07 evening) | Sourcing direction = **demand-first + automated Sinsang lookup**. Pipeline: Ably keyword scout (top 20) → бараа бүрд Sinsang lookup → real cost → KnowledgeGate rules → WeeklyWinners. Sinsang-д олдоогүй бараа winner болохгүй (cost байхгүй). Хэрвээ 1-2 долоо ажиллаад Sinsang-аас winner үүсгэхгүй бол **дараа** альтернатив source хайна (도매꾹/1688) — supply-first биш, target source-ыг swap хийсэн demand-first-ээр л. |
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
