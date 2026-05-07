# 🗺 VerCom Execution Roadmap

> **Version**: 2026-05-07 v5 (D13 corrected — Direction A confirmed; Phase 2A.0-B = Sinsang Lookup Pipeline; KnowledgeGate retains name + role)
> **Context**: Ганц хүн, локал Windows PC дээр ажиллаж байна. **2 company** — `F_BRAND` = **나무나** (Women's) + `M_BRAND` = **미누하** (Men's). MSSQL remote (`211.248.55.136`), Claude+Voyage API идэвхтэй, Ably гол pilot платформ.
> **Гол стратеги**: **Pilot 나무나 first**, дараа 미누하 рүү scale. Multi-brand infrastructure эхнээс бэлэн.
> **⚠️ Current state reality (2026-05-07 final clarification)**:
> - 2 brand аль хэдийн revenue үүсгэж байна — **나무나** (Naver SmartStore LIVE 2025-05-26, 구매대행) + **미누하** (Coupang LIVE 2025-04-14 + 11번가, 구매대행).
> - **Phase 1.5b PriceAdvisor delivered** — `ProductDecisions`-д бичиж байна, гэхдээ `cost = retail × 0.20` proxy. Sinsang lookup нэмэхэд бодит cost-аар recompute.
> - **Phase 2A.0 KnowledgeGate skeleton delivered** — `WeeklyWinners` хүснэгт + 5 index + 2 view, RuleEngine 3 шинэ gate, Smoke test 23 row → 9 PASS / 14 REJECT. **PASS row-ууд proxy cost-той учраас бодит winner биш, тестийн өгөгдөл — Phase 2A.0-B-ийг build хийсний дараа truncate хийж, бодит cost-аар дахин үнэлэх ёстой.**
> - **D13 (2026-05-07 final)** — Direction A confirmed. Pipeline = Ably keyword scout → бараа бүрд **автомат Sinsang lookup** → real cost → KnowledgeGate rules → WeeklyWinners. Phase 2A.0-B-ийн зорилго нь Sinsang lookup автоматжуулах.
> - **Server WTS schedule HOLD** (D11) — Phase 2A.0-B (Sinsang Lookup Pipeline)-аас бодит cost-той winner үүсэх хүртэл register лохгүй.
> - **Quality > quantity** (D12) — долоо хоногт **1-2 winner ч хангалттай**. Винтэй маш ховор тул 4h cadence-аар долоо хоног дамжуулж accumulate хийх зайлшгүй.
> → Энэ roadmap нь **vertical commerce expansion**-ийг төлөвлөж байна. Одоогийн 구매대행 business-ийг **disrupt хийхгүй**. Dual-model details: [13-DUAL-BUSINESS-MODEL.md](docs/business-knowledge/13-DUAL-BUSINESS-MODEL.md).
> **Голчлох зарчим**: "Build нэгхэн зүйл → production-д 1 долоо хоног ажиллуул → дараагийнх руу шилж." (Premature feature build НЭ)

---

## 📊 Overall Timeline (12+ долоо хоног / 3+ сар)

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Phase 0   │ 1 өдөр    │ Preflight + Multi-brand setup (2 brands seeded) │ ✅
│ Phase 1   │ 1-2 долоо │ AblyKeywordScout — keyword search → top 20      │ ✅ code
│ Phase 1.5a│ 3 өдөр    │ SourcingFilter (Products scope)                 │ ✅ code
│ Phase 1.5b│ 4 өдөр    │ PriceAdvisor (Sinsang-less, proxy cost)         │ ✅ delivered
│ Phase 1.5c│ 4 өдөр    │ PenaltyGuard skeleton (mock CSV)                │ ⏳ pending
│ Phase 2A.0-A│ 4 өдөр  │ KnowledgeGate skeleton (proxy cost)             │ ✅ delivered (rules + WeeklyWinners + idempotency)
│ ───────────────────── verification gate ─────────────────────────       │
│ Phase 2A.0-B│ 2 долоо │ ⭐ Sinsang Lookup Pipeline (real cost)          │ ← ШИНЭ КОНТЕКСТ
│             │         │   SinsangScraper (login + Patchright)           │
│             │         │   → SinsangSearcher (per KSR row → match)       │
│             │         │   → KnowledgeGate cost upgrade                  │
│             │         │   → WeeklyWinners with REAL Sinsang cost        │
│ Phase 2A.1│ 2 долоо   │ Decision layer (Stage / Tag / CS) — only after  │
│           │           │   ≥1 winner verified profitable                 │
│ Phase 2B  │ 3 долоо   │ 미누하 activation: Hiver + 4910 + scale         │
│ Phase 3A  │ 1 долоо   │ EzAdmin integration (40-50 orders/day trigger)  │
│ Phase 3B  │ 1 долоо   │ Sinsang visual (OPTIONAL — D11 gate dependent)  │
│ Phase 3C  │ 1 долоо   │ Cafe24 MarketPlus draft generator               │
│ Phase 4   │ 1 долоо   │ Dashboard (per-brand + consolidated)            │
│ Phase 5   │ (ongoing) │ Post-MVP advisory + 미누하 expansion            │
└─────────────────────────────────────────────────────────────────────────┘
```

> **Phase 3B Sinsang HOLD reason** (D11): Manual visual check-ээр Sinsang
> retail price нь Ably-ийн retail-аас бараг ялгаагүй (≤ 30% spread)
> harlagdah huritel margin pencillэж бүрэн боломжгүй. KnowledgeGate
> (P2A.0)-аар verified winner гартал Sinsang scraper build хийхгүй.
> Альтернатив бүхий source platform (도매꾹, 1688 шууд) илүү амар хэрэг.

### 🔄 Phase 1 scope pivot (2026-05-02)

**Хуучин**: TrendHunter (Ably Best 100, hourly) — saturated top product детект.
**Шинэ (одоо)**: **AblyKeywordScout** — DB-д хадгалсан keyword бүрээр `m.a-bly.com/search?...&sorting_type=POPULAR` дуудаж, **rank 100-300 window-аас** business-rule pre-filter дамжуулсан 100 барааны detail page-ийг enrich (like + 구매중) болгож, scoring-аар top 20 хадгалах.

**Шалтгаан** (business decision):
- Best/TODAY feed нь "хэт алдартай — миний орох орон зай байхгүй" — өрсөлдөөнт market-д arbitrage багатай.
- Rank 100-300 нь **хангалттай эрэлттэй боловч white-space-тэй** (course-derived insight).
- TrendHunter нь хадгалагдана, гэхдээ secondary signal болж, daily run биш.

**Гол кодын объект**: `src/agents/ably_keyword_scout.py`, `src/tasks/ably_keyword_scout.py`, `Keywords` + `KeywordSearchResults` хүснэгтүүд.

### 🎯 Pilot strategy — Why Women's first

1. **Phase 1-ийн бүх ажил** (TrendHunter, RankingMonitor, Ably scraper) — Women's platform дээр **аль хэдийн built** болсон.
2. **Ably 셀러스 entry barrier хамгийн доогуур** → fastest feedback loop.
3. **쿠팡 free photo trick** (Course Week 2) нь women's clothing-д илүү тохирно.
4. **Нэг brand-д rule engine tune** хийсний дараа Men-руу copy-paste хийх нь safer.
5. **Credential surface area 50% бага** эхэн үеэс начнах.

**Milestone acceptance gates (GO/NO-GO decision points)**:

| # | Milestone | Gate criteria |
|---|---|---|
| M0 | Environment ready | `pytest` + `db test-connect` + `scraper smoke-test` = all green |
| M1 | Data pipeline live | 7 дараалсан өдрийн full snapshot (5 category × 24h = 168 cycles) амжилттай |
| M2 | Rule layer live | SourcingFilter reject/pass rate > 90% accuracy (manual 20 sample review) |
| M3 | Decision layer live | Stage transition suggestions human-approved ≥ 70% тохиолдолд |
| M4 | Multi-platform | Hiver/Lookpin 2 шинэ платформ өдөр тутам хангалтай snapshot |
| M5 | Integration | EzAdmin CSV import → PenaltyGuard 1 долоо хоног live |
| M6 | Dashboard | Streamlit daily report автомат тогтоцтой |

---

# 🚦 Phase 0 — Preflight (1 өдөр)

**Зорилго**: Бүх build-ийн өмнө environment бүрэн бэлэн, repeatable болохыг баталгаажуулах.

### Deliverables
- `requirements.txt`-ийн бүх package суусан
- MSSQL DB амжилттай холбогддог
- Ably scraper 1 удаа live run хийж 100 бараа буцаадаг
- Email SMTP тохиргоо (Gmail app password) ажиллаж байгаа

### Tasks

| ID | Task | Command | Acceptance |
|---|---|---|---|
| P0.1 | Venv + packages суулгах | `py -3.12 -m venv venv-core; .\venv-core\Scripts\pip install -r requirements.txt` | `import pyodbc, playwright, patchright, loguru, pytest` бүгд OK |
| P0.2 | Playwright browser install | `.\venv-core\Scripts\playwright install chromium` | Chromium `~/.ms-playwright`-д байгаа |
| P0.3 | MSSQL Express ажиллаж байгаа эсэх шалгах | SQL Server Configuration Manager | `SELECT @@VERSION` query амжилттай |
| P0.4 | DB create | `sqlcmd -S localhost -E -Q "CREATE DATABASE VerCom"` | Database exists |
| P0.5 | DB schema create | `sqlcmd -S localhost -E -d VerCom -i DATABASE_SCHEMA.sql` | 6 хүснэгт үүссэн (inc. Brands, BrandPlatforms) |
| P0.6 | Brand seed verify | `SELECT * FROM Brands` | 2 мөр: 나무나 (F_BRAND) + 미누하 (M_BRAND) |
| P0.7 | `.env` from template | Copy `.env.example` → `.env`, fill 나무나 credentials | 나무나 Ably + SmartStore credentials set |
| P0.8 | DB smoke test | `python -c "from src.db import get_db; print(get_db().fetch_one('SELECT COUNT(*) FROM Brands'))"` | `(2,)` буцна |
| P0.9 | Ably scraper smoke test | `python -m src.tools.platforms.ably_scraper --limit 10 --category 전체` | 10 бараа консолд харагдана |
| P0.10 | Unit tests pass | `python -m pytest tests/ -v` | 39 passed |
| P0.11 | Git init + `.gitignore` шалгах | `git status` | `.env`, `venv*/`, `data/`, `browser_data/` gitignored |
| P0.12 | 나무나 info онбоард | `BRAND-SETUP-CHECKLIST.md` дагах | Tier 1+2+3 checklist 50%+ дууссан |

### Automation hook
Энэ phase-ийг CI болгож `scripts/preflight.py` файл бичиж болно (P1 дотор).

### 🆕 Brand onboarding sub-tasks (`BRAND-SETUP-CHECKLIST.md`)

Phase 0-ийн хамт:
- [x] 나무나 + 미누하 Tier 1+2 public info (scanned from `docs/business-doc/`)
- [ ] 나무나 target audience + brand voice + competitor list (chat-аас input)
- [ ] 나무나 Tier 3 `.env` credentials (SmartStore first, Ably 셀러스 next)
- [ ] 미누하 Coupang `.env` credentials (Coupang одоо revenue-тэй)
- [ ] 미누하 target audience + competitor list (pause until Phase 2B)

### Risks
- **Ably anti-bot**: Шинэ IP, шинэ user-agent хослолоор captcha гарах магадлалтай. Fix: patchright + visible browser + manual intervention fallback.
- **MSSQL driver**: ODBC Driver 17 or 18 шаардлагатай. Microsoft docs-оос download.
- **Brand credential confusion**: `BRAND_F_*` vs `BRAND_M_*` namespace-аар сэргийлэх + strict unit tests.

---

# ⚡ Phase 1 — Pilot: 나무나 Ably Go-Live (1 долоо хоног)

**Зорилго**: TrendHunter + RankingMonitor-г **나무나 (F_BRAND, Women's)** нэрийн дор бодит цагаар хөдөлгөж, 7 өдрийн тасралтгүй ажиллагааг баталгаажуулах.

**나무나 scope** (pilot only — 미누하 тодорхой bootstrap хүртэл touch хийхгүй):
- Ably: Best 100 × 5 category × 24 цаг
- All snapshots + products → `BrandID = F_BRAND`-д хуваагдана

### Already done (code level)
- ✅ `src/agents/trend_hunter.py`
- ✅ `src/agents/ranking_monitor.py`
- ✅ `src/tasks/hourly_trend_scan.py`
- ✅ `src/tasks/daily_ranking_snapshot.py`
- ✅ DB schema (Products, RankingSnapshots, SystemLogs)

### Deliverables (Phase 1 only)
- Win Task Scheduler-д 2 task register хийсэн
- 24/7 хяналтын dashboard (заавал Streamlit биш, простой `tail -f logs/*.log`)
- Email alert: new entrant detected + scraper failed
- 7 өдрийн snapshot data (7 × 24 × 5 категори = **840 scrape cycle**)

### Tasks

| ID | Task | Priority | Est. |
|---|---|---|---|
| P1.1 | `scripts/preflight.py` — Bootstrap checker бичих | P1 | 1h |
| P1.2 | `TrendHunter.run()`-ийн unit test (mock scraper) | P1 | 2h |
| P1.3 | 1 хэсэг hourly scan live run — Log inspection | P1 | 30min |
| P1.4 | 1 бүтэн өдрийн hourly scan (24 run × 5 cat) | P1 | 24h (passive) |
| P1.5 | Win Task Scheduler XML үүсгэж register | P1 | 1h |
| P1.6 | `daily_ranking_snapshot.py` live 1 week run | P1 | 7d (passive) |
| P1.7 | Email notification template (Korean + MN) | P2 | 1h |
| P1.8 | **Scrape failure retry policy** (3 attempts, 10min gap) | P1 | 1h |
| P1.9 | DB growth monitoring (RankingSnapshots size alert) | P2 | 30min |

### Win Task Scheduler setup
```powershell
# As admin:
schtasks /Create /TN "VerCom-HourlyScan" /TR "D:\VerticalCom\VerCom\venv-core\Scripts\python.exe -m src.tasks.hourly_trend_scan" /SC HOURLY /RL HIGHEST /F
schtasks /Create /TN "VerCom-DailySnapshot" /TR "D:\VerticalCom\VerCom\venv-core\Scripts\python.exe -m src.tasks.daily_ranking_snapshot" /SC DAILY /ST 08:00 /RL HIGHEST /F
```

### Acceptance / M1 gate
- [ ] 7 өдрийн DB snapshot completeness > 95% (missing slots < 5%)
- [ ] Captcha intervention count = 0 (эсвэл email alert amжиллаж байсан)
- [ ] Log rotation ажиллаж байна (зөвхөн 30 хоногийн лог)
- [ ] DB size < 500MB (7 хоногт)

### Risks + mitigation
- **Risk**: Ably-оос UI өөрчлөгдвөл scraper бүхэлдээ унана.
  - **Mitigation**: Selector-уудыг `src/tools/platforms/ably_selectors.py` файлд нэгтгэж **single point of change** болгох.
- **Risk**: Компьютер унтарсан тохиолдолд scheduled task-ууд зогсоно.
  - **Mitigation**: Power plan "High Performance" + sleep disable. Эсвэл cloud VM-руу шилжих (Phase 5).

---

# 🔍 Phase 1.5 — Rule Layer (2 долоо хоног)

**Зорилго**: Course-аас гаргасан 60+ business rule-ийг агентуудын шийдвэрт шууд холбох.

### Already done
- ✅ `src/knowledge/rules.py` — RuleEngine (smoke-tested)
- ✅ `src/agents/sourcing_filter.py` — SourcingFilter agent
- ✅ `docs/business-knowledge/11-BUSINESS-RULES-DB.md`

### Deliverables
1. **SourcingFilter live** — TrendHunter-ийн дараа chained
2. **PriceProgressionAdvisor** агент бичигдэж, RankingMonitor-д integrate
3. **PenaltyGuard** агент placeholder (EzAdmin CSV-гүйгээр rule-only demo)

### Sub-phases

## Phase 1.5a — SourcingFilter go-live (3 өдөр)

| ID | Task | Est. |
|---|---|---|
| P15a.1 | `SourcingFilter.run()` 50 sample-д dry-run, manual review | 2h |
| P15a.2 | Brand exclusion list-ийг өргөтгөх (추가 브랜드 + Ably-аас 관찰) | 1h |
| P15a.3 | `hourly_trend_scan.py`-д chained call нэмэх (TrendHunter → SourcingFilter) | 1h |
| P15a.4 | `StatusReason` column-ийг UI log-д харуулах | 30min |
| P15a.5 | Daily `rejection_breakdown` email digest | 1h |
| P15a.6 | **M2 gate**: Manual 20 sample review — accuracy ≥ 90% | - |

## Phase 1.5b — PriceProgressionAdvisor (4 өдөр) ✅ DELIVERED 2026-05-07

| ID | Task | Status | Notes |
|---|---|---|---|
| P15b.1 | `src/agents/price_advisor.py` бичих | ✅ | KeywordSearchResults → RuleEngine → ProductDecisions, idempotent (`UQ_PD_ScoutResult_Source` + pre-check) |
| P15b.2 | Velocity proxy from `vw_ProductTrend` (7d window) | ✅ | `db_manager.velocity_proxy_for(product_sno, lookback_hours=168)` |
| P15b.3 | Daily digest in MorningBrief | ✅ | `vw_LatestProductDecisions` row → brief sections |
| P15b.4 | Notion sync | ⏸ | Phase 4 dashboard-д шилжсэн |
| P15b.5 | Live 7 day run | 🔒 | **Server WTS register HOLD** (D11) — Sinsang risk gate; dev laptop-д manual run амжилттай |

**Шинэ deliverables нэмэгдсэн** (PRD-д байгаагүй):
- `scripts/price_advisor_migration.sql` — `ProductDecisions` table + 4
  index + `vw_LatestProductDecisions` view + `vercom_app` GRANT.
- `src/utils/scout_health.py` — Cloudflare block detect + cooldown
  (SystemLogs `cloudflare_blocked` CRITICAL → `ABLY_BLOCK_COOLDOWN_HOURS`
  идэвхтэй).
- `AblyScraper.pre_warm()` — persistent profile cookie refresh, scheduler
  run-ийн өмнө Cloudflare risk-ийг бууруулна.
- MorningBrief — `vw_ProductTrend`-ээс **Top rising / Top sinking / New
  keyword entrants** section, season aggregation CTE refactor.
- WTS infra — `deploy/tasks/VerCom-AblyKeywordScout-Hourly.xml.template`
  (every 4h, 3×10min retry) + `VerCom-PriceAdvisor-Daily.xml.template`
  (08:15 daily, 2×5min retry) + `deploy/05-wts-register.ps1` updated.
  Бүх template structurally validated (`scripts/verify_task_xml.py`).

**Cost model caveat** (D11):
- `cost = retail × PRICE_COST_RATIO=0.20` нь зөвхөн **proxy** — Sinsang
  бодит wholesale үнэ хараахан байхгүй учир. Энэ proxy буруу бол `Lift`
  decision label давах магадлал маш бага.
- Бодит sales velocity байхгүй (өөрийн SmartStore data EzAdmin import
  хүртэл) → одоогийн бүх decision `Hold` эсвэл `FloorPrice` (одоо ажиглаж
  байгаа).
- Тиймээс **PriceAdvisor нь P2A.0 KnowledgeGate-д "хямд cost-той бараа +
  pricing rule violation байхгүй" гэдгийн **input signal** болгож
  ашиглана**, sourcing trigger биш.

## Phase 1.5c — PenaltyGuard skeleton (4 өдөр)

| ID | Task | Est. |
|---|---|---|
| P15c.1 | `src/agents/penalty_guard.py` бичих | 3h |
| P15c.2 | **Manual CSV template**: `data/pending_orders.csv` (order_id, placed_at, shipped) | 1h |
| P15c.3 | Rule engine integration (SLA check) | 1h |
| P15c.4 | 4 цаг тутамд run-дах task | 30min |
| P15c.5 | Email escalation ladder (WARN / URGENT / CRITICAL) | 2h |

### Acceptance / M2 gate
- [ ] SourcingFilter manual 20-sample accuracy ≥ 90%
- [ ] PriceAdvisor 5 SKU-д амжилттай lift suggest хийлээ
- [ ] PenaltyGuard mock CSV-д 3 сценари (on-time, warn, critical) зөв detect хийлээ

---

# ✅ Phase 2A.0-A — KnowledgeGate skeleton (DELIVERED 2026-05-07)

> **Status**: Built end-to-end. Files: `scripts/knowledge_gate_migration.sql`, `src/agents/knowledge_gate.py`, `src/tasks/weekly_winner_ranker.py`, `scripts/verify_weekly_winners.py`, RuleEngine extensions (3 шинэ gate), DBManager 4 helper.
>
> Smoke test: F_BRAND, 23 row → 9 PASS / 14 REJECT (rejection breakdown: pricing.min_low_cost 9, market_deviation 4, season_match 1). Idempotency confirmed (re-run → 23 skipped).
>
> **Caveat**: Cost is currently **proxy** (`retail × 0.20`). PASS row-ууд "хэрвээ Sinsang-д энэ cost-той олдвол winner" hypothesis-тэй — бодит cost биш. Phase 2A.0-B (Sinsang Lookup) build хийсний дараа 23 demo row-ыг truncate хийж, real Sinsang cost-аар дахин үнэлэх ёстой. Бодит сервер deploy хүртэл хүлээгдэнэ.

## Built artifacts (Phase 2A.0-B-д бүгд reused)

| Artifact | Reused as-is? |
|---|---|
| `RuleEngine.cost_ratio_gate` / `market_deviation_gate` / `season_gate` | ✅ |
| `matches_sourcing_brand` / `matches_sourcing_detailed` / `matches_sinsang_sale_tag` | ✅ |
| `WeeklyWinners` table schema | 🟡 v2 migration adds Sinsang columns |
| `vw_LatestWeeklyWinners` / `vw_PendingWeeklyWinners` | ✅ (view уншиж байгаа column нэмэгдэнэ) |
| Idempotency `UQ_WW_ScoutResult_Source` | ✅ |
| `keyword_price_medians()` / `latest_winner_scout_ids()` / `latest_price_decisions_by_scout()` | ✅ |
| `verify_weekly_winners.py` | ✅ |
| `.env` knobs (SOURCING_RETAIL_THRESHOLD/COST_LIMIT/MARKET_DEVIATION_RATIO/KG_TOP_N) | ✅ |
| `KnowledgeGate.run()` pipeline | 🟡 cost source upgrade only (proxy → Sinsang lookup result) |

---

# 🎯 Phase 2A.0-B — Sinsang Lookup Pipeline (NEW SPRINT, 2 долоо)

> **Шалтгаан** (D13 final, 2026-05-07): User-ийн confirmed pipeline — Ably keyword scout (top 20) → бараа бүрд **автомат Sinsang lookup** → real wholesale cost → KnowledgeGate rules → WeeklyWinners. Одоогийн сан дотор зөвхөн алхам #2 (Sinsang lookup) л дутагдаж байна. Бусад infra бэлэн.

## Зорилго / Pipeline

```
[1] AblyKeywordScout  →  KeywordSearchResults (top 20 per keyword)        ✅ DONE
                              │ (history accumulates per scan, every 4h)
                              ▼
[2] SinsangSearcher   →  per KSR row: search Sinsang by Korean name       ❌ TO BUILD
                              │ (best-match scoring → SinsangMatches)
                              ▼  (if found) real_wholesale_cost
[3] KnowledgeGate     →  apply ALL knowledge rules                        ✅ logic ready
                         (sourcing.* + pricing.* with REAL cost)              (cost source upgrade only)
                              │
                              ▼  PASS|REJECT
[4] WeeklyWinners     →  candidate row (CostSource='sinsang_real')         ✅ schema 80%
                              │
                              ▼
[5] vw_PendingWeeklyWinners → manual review (1-2 winner / week expected)  ✅ view ready
                              │
                              ▼
[6] Server WTS schedule (D11 lift after first verified winner)            ✅ infra ready (HOLD)
```

## Tasks (NEW SPRINT — execute in fresh chat context)

### Phase 2A.0-B.1 — SinsangScraper (4-5 өдөр)

| ID | Task | Notes |
|---|---|---|
| P2A0B.1.1 | `src/tools/platforms/sinsang_scraper.py` — login + search | Mirror `ably_scraper.py`. Patchright stealth + persistent profile (`browser_data/sinsang/`). Login: `BRAND_F_SINSANG_USERNAME/PASSWORD` env vars (нэмж .env-д). |
| P2A0B.1.2 | `pre_warm()` method (cookie refresh) | Mirror `AblyScraper.pre_warm()` |
| P2A0B.1.3 | `search_by_keyword(keyword, limit=10)` → `list[SinsangSearchResult]` | Korean keyword (e.g., product name fragment) → Sinsang top 10. Returns SinsangSno, ProductURL, Title, WholesaleCost, ImageURL, Tags |
| P2A0B.1.4 | `fetch_detail(sno)` → `SinsangProduct` | full product detail (cost, color/size variants, IsOnSale tag, vendor info) |
| P2A0B.1.5 | Cloudflare/anti-bot detect → SystemLogs `sinsang_blocked` | Mirror Ably cooldown pattern (`SINSANG_BLOCK_COOLDOWN_HOURS=6`) |
| P2A0B.1.6 | Manual unlock task | `src/tasks/sinsang_unlock.py` (interactive headed run) |

### Phase 2A.0-B.2 — SinsangSearcher agent (3 өдөр)

| ID | Task | Notes |
|---|---|---|
| P2A0B.2.1 | `scripts/sinsang_lookup_migration.sql` | New tables: `SinsangCatalog` (cached scrapes) + `SinsangMatches` (per-KSR row → best match link) + 2 views + grants |
| P2A0B.2.2 | `src/agents/sinsang_searcher.py` | For each KSR row not yet matched: extract Korean keyword from ProductName (drop emojis/brackets/numbers) → `SinsangScraper.search_by_keyword()` → score matches (title similarity, price band, tag overlap) → save best match to SinsangMatches |
| P2A0B.2.3 | Match scoring algorithm | Cosine on Korean keyword overlap + price-band check (sinsang_cost ≤ ably_retail × 0.5) → confidence score 0-1. Threshold ≥ 0.5 = "found", < 0.5 = "no match" |
| P2A0B.2.4 | Idempotency | Skip KSR rows already matched (success or "no_match" caching, 7d TTL) |
| P2A0B.2.5 | DBManager helpers | `insert_sinsang_match_batch`, `latest_unmatched_ksr_ids`, `sinsang_match_for(scout_result_id)` |
| P2A0B.2.6 | `src/tasks/sinsang_search_pass.py` scheduler entry (after scout) | every 4h, ~30 min after `ably_keyword_scout` cron |

### Phase 2A.0-B.3 — KnowledgeGate cost source upgrade (1 өдөр)

| ID | Task | Notes |
|---|---|---|
| P2A0B.3.1 | `WeeklyWinners` migration v2 | Add columns: `SinsangSno`, `SinsangProductURL`, `SinsangCost`, `SinsangMatchedAt`, `SinsangMatchConfidence`, `CostSource` ('sinsang_real' \| 'proxy_ratio') |
| P2A0B.3.2 | `KnowledgeGate._evaluate_row()` upgrade | If `sinsang_match_for(scout_result_id)` returns a row with confidence ≥ threshold → use real cost; else fallback to proxy + mark CostSource='proxy_ratio' |
| P2A0B.3.3 | Truncate 23 demo rows | `DELETE FROM WeeklyWinners WHERE CostSource IS NULL` (legacy proxy-only rows) |
| P2A0B.3.4 | `vw_PendingWeeklyWinners` view update | Filter `CostSource = 'sinsang_real'` only (proxy rows hidden from manual review queue) |

### Phase 2A.0-B.4 — Verify + first winner (1 долоо passive)

| ID | Task | Notes |
|---|---|---|
| P2A0B.4.1 | `python -m scripts.verify_sinsang_lookup` | Sanity check: how many KSR rows matched, average confidence, top 5 match samples |
| P2A0B.4.2 | First end-to-end run on F_BRAND | Expect very few PASS rows (1-2 / week realistic per D12). Most KSR will be "no_match" or REJECT |
| P2A0B.4.3 | Manual physical verify on first PASS | Sinsang-аас бараа захиалж бодит cost + delivery validate |
| P2A0B.4.4 | Calibration loop (if no winner after 1 week) | Adjust matching threshold OR PRICE_COST_RATIO OR add альтернатив source (도매꾹 / 1688) |
| P2A0B.4.5 | M2.0 gate review | ≥1 verified profitable winner → lift D11 → register WTS |

## Acceptance / M2.0 gate (Phase 2A.0-B exit)

- [ ] SinsangScraper successfully reads ≥10 Sinsang products without Cloudflare block
- [ ] SinsangSearcher matches ≥30% of KSR rows to a Sinsang product (confidence ≥ 0.5)
- [ ] KnowledgeGate produces at least 1 PASS row with `CostSource='sinsang_real'` per week
- [ ] ≥1 PASS row manually verified profitable (margin ≥ 40% by physical 사입 test)
- [ ] Rejection breakdown shows balanced rule-fire distribution (no single rule rejecting >80%)

**M2.0 хангагдвал** → Server WTS register идэвхжих (D11 lift) + Phase 2A.1 (decision layer) start.
**M2.0 хангагдахгүй бол** → Альтернатив wholesale source хайх (도매꾹 OR 1688) — pipeline-ийн алхам #2 (SinsangSearcher) хадгалагдана, source platform л солигдоно.

---

# 🔭 Phase 2A.1 → Phase 5 — Future phases (compact summary)

> **Дэлгэрэнгүй task table, sub-phase, M-gate** — [`docs/roadmap-archive.md`](docs/roadmap-archive.md).
> Доор зөвхөн scope, time estimate, gate-ийн **толгой мэдээлэл** үлдээв.
> Аль нэг phase-ийг идэвхжүүлэх үед энэ summary-г архиваас буцаан задлаарай.

| Phase | Хугацаа | Зорилго | Гол deliverables | Gate |
|---|---|---|---|---|
| **2A.1** Decision Layer | 2 долоо | Rule-based agent-уудыг өргөтгөх + human-in-the-loop | StageTransitionDecider, TagAutoManager (recommend-only), CSTemplateResponder, Notion sync, LLM budget tracker | M3: stage transition human-approved ≥ 70% |
| **2B** 미누하 + Multi-Platform | 3 долоо | M_BRAND activate + multi-brand refactor + 4 шинэ scraper | Hiver, 4910 (M), Zigzag, Brandi (F); 7 платформ × 5 category | M4: 7 өдөр тасралтгүй, captcha rate < 2% |
| **3A** EzAdmin integration | 1 долоо | Бодит sales data-руу холбох (CSV watcher) | `ezadmin_csv.py`, `Orders`/`OrderLines` schema, real PenaltyGuard | — |
| **3B** Sinsang visual (OPTIONAL) | 1 долоо | Sinsang vendor search via Gemini Vision | SourcingPro agent, vendor reputation scoring | M2.0 + manual evidence Sinsang margin viable |
| **3C** Cafe24 MarketPlus | 1 долоо | Listing draft generator (human-approve) | Login persist, MarketPlus field mapping | M5: 1 SKU draft + human approval |
| **4** Dashboard | 1 долоо | Streamlit + Notion daily digest + weekly email | 6-tab `app.py`, weekly chart-with-PNG email | — |
| **5** Advisory (ongoing) | rolling | Tax / revenue coach / photo QA / coordi designer | TaxStrategyAdvisor, RevenueCoach, PhotoQualityChecker, CoordiDesigner | — |

**Hard pre-requisite for Phase 2A.0**: Phase 1.5b PriceAdvisor delivered ✅ (2026-05-07).
**Hard pre-requisite for Phase 2A.1**: M2.0 KnowledgeGate gate passed (≥1 verified winner with manual margin proof).
**Hard pre-requisite for Phase 2B**: 나무나 Phase 2A.0 live + 미누하 Hiver 셀러 approval.
**Hard pre-requisite for Phase 3A (EzAdmin)**: 40-50 захиалга/өдөр (locked decision **D6**).
**Hard pre-requisite for Phase 3B (Sinsang)**: D11 risk gate explicitly lifted via M2.0 winner verification.

---

# 📅 Sprint Plan (refreshed 2026-05-07 — Sinsang Lookup focus)

## Sprint 5 (5월 7) — Phase 2A.0-A delivered ✅

KnowledgeGate skeleton built end-to-end in half a day:
- `scripts/knowledge_gate_migration.sql` (WeeklyWinners + 5 indexes + 2 views + grants)
- `RuleEngine` 3 шинэ gate (cost_ratio, market_deviation, season)
- `DBManager` 4 шинэ helper
- `src/agents/knowledge_gate.py` + `src/tasks/weekly_winner_ranker.py`
- `scripts/verify_weekly_winners.py`
- Smoke test: 23 row → 9 PASS / 14 REJECT, idempotency verified

Caveat: Cost зөвхөн proxy. Phase 2A.0-B (Sinsang lookup) build хийгдэхэд real cost-аар recompute.

## Sprint 6 (5월 8-14) — SinsangScraper
**Focus**: Phase 2A.0-B.1 (login, search, detail, anti-bot cooldown)

| Day | Task | Output |
|---|---|---|
| Mon | P2A0B.1.1 + 1.2 — `sinsang_scraper.py` + `pre_warm()` | Patchright login working manually |
| Tue | P2A0B.1.3 — `search_by_keyword()` | Returns top 10 SinsangSearchResult per query |
| Wed | P2A0B.1.4 — `fetch_detail(sno)` | Full SinsangProduct (cost, variants, IsOnSale) |
| Thu | P2A0B.1.5 — Cloudflare cooldown integration | SystemLogs `sinsang_blocked` works |
| Fri | P2A0B.1.6 — `sinsang_unlock.py` task | Manual unlock CLI |
| Sat | Smoke test: 20 Korean keywords → result rate | ≥80% return ≥1 result |
| Sun | Retro + matching strategy decision | Pure keyword vs LLM-aided |

## Sprint 7 (5월 15-21) — SinsangSearcher agent
**Focus**: Phase 2A.0-B.2 (per-KSR auto-lookup + match scoring)

| Day | Task | Output |
|---|---|---|
| Mon | P2A0B.2.1 — `sinsang_lookup_migration.sql` | SinsangCatalog + SinsangMatches tables |
| Tue-Wed | P2A0B.2.2 + 2.3 — `sinsang_searcher.py` + scoring | Match confidence working |
| Thu | P2A0B.2.4 — Idempotency + 7d TTL | Re-run safety |
| Fri | P2A0B.2.5 — DBManager helpers | DTOs + batch helpers |
| Sat | P2A0B.2.6 — `sinsang_search_pass.py` task entry | Local CLI works (no WTS) |
| Sun | First lookup run on F_BRAND existing 23 KSR rows | Match rate report |

## Sprint 8 (5월 22-28) — KnowledgeGate cost upgrade + first winner
**Focus**: Phase 2A.0-B.3 + 2A.0-B.4

| Day | Task | Output |
|---|---|---|
| Mon | P2A0B.3.1 — `WeeklyWinners` migration v2 | Sinsang columns + CostSource added |
| Tue | P2A0B.3.2 — `KnowledgeGate._evaluate_row()` upgrade | Real cost when match exists |
| Wed | P2A0B.3.3 — Truncate proxy demo rows | `DELETE WHERE CostSource IS NULL` |
| Wed | P2A0B.3.4 — `vw_PendingWeeklyWinners` filter update | Only sinsang_real shown |
| Thu | First end-to-end pipeline run | KSR → Sinsang search → KnowledgeGate → WeeklyWinners |
| Fri | P2A0B.4.1 — `verify_sinsang_lookup.py` | Sanity report |
| Sat | First physical 사입 test on top PASS row | Real margin data |
| Sun | M2.0 gate review | Lift D11 OR adjust matching/cost ratio |

## Sprint 9 (5월 29 - 6월 4) — D11 decision point
**Focus**: Either lift D11 (server WTS register + Phase 2A.1 start) OR add alternative source

**Branch A** (D11 lifted, ≥1 verified profitable winner):
| Day | Task | Output |
|---|---|---|
| Mon | `deploy/05-wts-register.ps1` actual run on server PC | 5 tasks scheduled (scout + price_advisor + sinsang_search_pass + weekly_winner_ranker + morning_brief) |
| Tue-Wed | 48h burn-in monitoring | SystemLogs healthy, accumulates data |
| Thu | Phase 2A.1 kickoff — StageTransitionDecider scaffold | Code merged |
| Fri-Sun | TagAutoManager (recommend-only) | Suggestions in MorningBrief |

**Branch B** (Sinsang yields no winner after 1 full week):
| Day | Task | Output |
|---|---|---|
| Mon-Wed | Build secondary lookup source — `domaeguk_scraper.py` OR `cn1688_scraper.py` | Additional catalog accessible |
| Thu | Generalize `SinsangSearcher` → `SourcingLookup` (per-platform pluggable) | `LookupPlatform` Protocol |
| Fri-Sun | Re-run pipeline with secondary source | Acceptance retry |

## Sprint 10 (6월 5-11) — PenaltyGuard skeleton + M2 final
**Focus**: Phase 1.5c + M2.0 gate close-out

| Day | Task | Output |
|---|---|---|
| Mon-Wed | P15c.1-5 all penalty tasks | Mock CSV flow |
| Thu | Integration test | 3 scenario pass |
| Fri | Sprint retro + Phase 2A.1 plan | M2.0 gate decision |
| Sat-Sun | Documentation + cleanup | ROADMAP v6 |

---

# 🎛 Operational cadence (ongoing)

Бүх phase-ийн дараа ажиллах **стандарт operations rhythm**:

### Өдөр бүр (automated)
- `00:00, 04:00, 08:00, ... 20:00`: Hourly scan (6 run/day × 5 cat)
- `08:00`: Daily ranking snapshot + RankingMonitor
- `08:15`: PriceProgressionAdvisor
- `08:30`: StageTransitionDecider
- `09:00`: TagAutoManager recommend
- `09:30`: Daily Notion digest
- `Every 4h`: PenaltyGuard

### Долоо хоног бүр
- Sunday 09:00: Weekly email summary
- Sunday 18:00: Manual retrospective (30 min)

### Сар бүр
- 1st of month 08:00: RevenueCoach tier report
- 15th of month 08:00: DB integrity check + backup

### Улирал бүр
- TaxStrategyAdvisor quarterly report
- Rule engine review (new course ingest?)

---

# 🧩 Cross-cutting concerns

## 1. Secret management
- `.env` файлыг **Git-д хэзээ ч commit хийхгүй**
- API key rotation schedule: Anthropic + Voyage = улирал бүр

## Alerting (D1 = no email)
- Console-аар loguru INFO/WARN/ERROR
- `SystemLogs` хүснэгтэд 'ERROR' + 'CRITICAL' level
- Streamlit "Alerts" tab (Phase 4) — visual indicator
- Future: Slack/Telegram webhook-руу шилжих боломж нээлттэй (зөвхөн ENV var өөрчлөх)

## 2. Backup strategy
- MSSQL: Weekly full backup → `data/backups/` (retention 8 weeks)
- Code: Git + weekly push to GitHub private repo

## 3. Observability
- Loguru structured logs → `logs/YYYY-MM-DD.log`
- DB `SystemLogs` хүснэгт — ERROR/CRITICAL level
- Email alerts on CRITICAL

## 4. Cost tracking
- **Claude API**: Monthly budget alert at $30 (hard cap $100)
- **Voyage**: Monthly budget (Free tier амжилттай бол $0)
- **Gemini**: Google AI Studio free tier
- **Computer electricity**: 24/7 uptime → monitoring

## 5. Testing strategy
- Unit tests: `pytest tests/` (target ≥ 60% coverage)
- Integration: Weekly scraper smoke test (cron + assert)
- Golden tests for LLM output (snapshot-based)

---

# 🔒 Locked Decisions (2026-05-01 → 2026-05-07)

| # | Decision | Choice | Implication |
|---|---|---|---|
| D1 | Email provider | **None** — console log only | `EMAIL_ENABLED=false`. Alerts зөвхөн `logs/` + `SystemLogs` table-д |
| D2 | Cloud backup | GitHub private (default) | Git push schedule (weekly) |
| D3 | Power strategy | **Always-on PC** | Sleep disabled, High Performance power plan |
| D4 | Notion workspace | Personal (default) | MCP already connected |
| D5 | Phase 2B first platform | **Zigzag** (나무나 expansion) | Brandi → Hiver → 4910 → Lookpin order |
| D6 | EzAdmin integration | **Delay** until 40-50 orders/day | Phase 3A push to Phase 4+; mock CSV fallback |
| D7 | CS template tone | Mixed (per template, default) | CSResponder to be revisited in Phase 2A.1 |
| **D8** | **Multi-brand setup** | **2 companies** (Men + Women) | DB schema multi-tenant from day 1 |
| **D9** | **Pilot brand** | **나무나 (Women's)** | Ably first; Men (Hiver) added Phase 2B |
| **D10** | **미누하 activation** | **After 나무나 M2 gate passes** | Typically week 5-6 |
| **D11** | **Sinsang lookup gate** (2026-05-07) | **HOLD server WTS register** until Phase 2A.0-B (Sinsang lookup) produces ≥1 PASS row with `CostSource='sinsang_real'` manually verified to have ≥40% margin via physical 사입 test. | `PRICE_COST_RATIO=0.20` нь зөвхөн proxy. KnowledgeGate-ийн PASS row real cost-той болж, тэр нь margin verify хийгдсэний дараа л server-т WTS register лохд бэлэн. |
| **D12** | **Quality > quantity** (2026-05-07) | **1-2 winners/week is sufficient**. KnowledgeGate is a **strict pass-all-rules gate**, not a ranked sort. Винтэй маш ховор тул 4h cadence-аар долоо хоног дамжуулж accumulate. | Better to surface 1 high-confidence candidate than 20 mediocre ones. Manual review is a feature, not a regression. |
| **D13** | **Sourcing direction = DEMAND-FIRST + AUTO Sinsang lookup** (2026-05-07 evening, final) | Pipeline = Ably keyword scout (top 20) → бараа бүрд **автомат Sinsang lookup** → real cost → KnowledgeGate rules → WeeklyWinners. Sinsang-д олдоогүй бол winner болохгүй (cost байхгүй). | Earlier "supply-first" pivot (same date afternoon) was based on a misinterpretation; reverted. Original `08-AI-AUTOMATION-OPPORTUNITIES.md` design (TrendHunter → SourcingPro Sinsang search) confirmed correct. If Sinsang yields no winner after 1 full week, swap source to 도매꾹/1688 — direction stays demand-first. |

---

# ✅ Next immediate action (next session, 2026-05-08+)

**Recommended**: Sprint 6 Day 1 = Phase 2A.0-B.1.1 (`sinsang_scraper.py` skeleton).

```powershell
# 1. Add Sinsang credentials to .env first
notepad .env
# Add:
#   BRAND_F_SINSANG_USERNAME=...
#   BRAND_F_SINSANG_PASSWORD=...
#   SINSANG_BLOCK_COOLDOWN_HOURS=6
#   SINSANG_MATCH_CONFIDENCE_MIN=0.5

# 2. Read Ably scraper as pattern reference
notepad src\tools\platforms\ably_scraper.py

# 3. Build src/tools/platforms/sinsang_scraper.py
#    Methods: pre_warm(), search_by_keyword(keyword, limit=10), fetch_detail(sno)
#    Stealth: Patchright + persistent profile (browser_data/sinsang/)
#    Anti-bot: SystemLogs 'sinsang_blocked' + cooldown integration

# 4. Smoke test against 5 Korean keywords from Keywords table
.\venv\Scripts\python.exe -c "from src.tools.platforms.sinsang_scraper import SinsangScraper; ..."

# 5. (Sprint 7) Build sinsang_searcher.py + lookup migration
```

**Re-use checklist for new context**:
- ✅ `RuleEngine` 3 шинэ gate (cost_ratio_gate, market_deviation_gate, season_gate) — ажиллаж байна
- ✅ `WeeklyWinners` table — migration v2-р extend хийгдэх (Sinsang columns)
- ✅ Idempotency pattern, verify scripts, env knobs — reused
- ✅ `KnowledgeGate` агент **БҮРЭН HOLD** (нэр + role хэвээр; cost source л upgrade)
- 🆕 `SinsangScraper` (Patchright login), `SinsangSearcher` agent, `sinsang_search_pass` task — шинээр build
- 🆕 `SinsangCatalog` + `SinsangMatches` tables, `WeeklyWinners` v2 migration

**DO NOT** run on server (`deploy\05-wts-register.ps1`) until D11 lift criteria met (≥1 verified profitable winner via M2.0 gate, Sprint 9).

---

# 🤝 Handoff cheat-sheet for new chat context

> **Энэ chat-аар үргэлжлүүл — энд бичсэн state нь шинэ context-д бэлэн.**
> Шинэ session нээхэд CLAUDE.md + энэ ROADMAP.md уншсанаар "Sinsang Lookup Pipeline (Phase 2A.0-B)" гэж юу гэдгийг шууд ойлгох ёстой.

## Direction (1 өгүүлбэр)

**User confirmed pipeline (D13 final, 2026-05-07 evening)**:
`Ably keyword scout (top 20) → бараа бүрд автомат Sinsang lookup → real cost → KnowledgeGate rules → WeeklyWinners. Долоо хоногт 1-2 winner ч хангалттай (ховор учир 4h cadence-аар accumulate).`

Одоогийн дутуу алхам = **#2 Sinsang lookup автоматжуулалт** (бусад нь бүгд бэлэн).

## Quick state recap

- ✅ **Phase 1**: AblyKeywordScout + ProductMetricsHistory + vw_ProductTrend (code ready, server WTS HOLD by D11)
- ✅ **Phase 1.5a**: SourcingFilter (Products scope; KSR pipeline-аар superseded)
- ✅ **Phase 1.5b**: PriceAdvisor (proxy cost — Sinsang lookup нэмэхэд real cost-аар recompute)
- ✅ **Phase 2A.0-A**: KnowledgeGate skeleton + WeeklyWinners + RuleEngine 3 шинэ gate (proxy cost mode-оор built)
- ⭐ **Phase 2A.0-B**: SinsangSearcher pipeline — **NEXT SPRINT (the actual missing piece)**
- ⏸ **Phase 1.5c**: PenaltyGuard skeleton (mock CSV) — pending after 2A.0-B

## What changes in Phase 2A.0-B (no rename, just fill the gap)

| Component | Action |
|---|---|
| `src/agents/knowledge_gate.py` | **KEEP name + most logic**. Only `_evaluate_row()` cost source switches (Sinsang real → fallback proxy). |
| `src/tasks/weekly_winner_ranker.py` | **KEEP** — runs after sinsang_search_pass. |
| `WeeklyWinners` table | Migration v2 adds: `SinsangSno`, `SinsangProductURL`, `SinsangCost`, `SinsangMatchedAt`, `SinsangMatchConfidence`, `CostSource` ('sinsang_real' \| 'proxy_ratio') |
| **NEW** `src/tools/platforms/sinsang_scraper.py` | Patchright login + search + detail (mirror `ably_scraper.py`) |
| **NEW** `src/agents/sinsang_searcher.py` | Per KSR row → Sinsang lookup → save SinsangMatches |
| **NEW** `src/tasks/sinsang_search_pass.py` | Scheduler entry, runs every 4h, ~30min after scout |
| **NEW** `scripts/sinsang_lookup_migration.sql` | SinsangCatalog + SinsangMatches tables + views |
| **NEW** `.env` keys | `BRAND_F_SINSANG_USERNAME` / `_PASSWORD`, `SINSANG_BLOCK_COOLDOWN_HOURS=6`, `SINSANG_MATCH_CONFIDENCE_MIN=0.5` |

## Files reused as-is (no rebuild)

| File | Purpose |
|---|---|
| `scripts/knowledge_gate_migration.sql` | Base WeeklyWinners schema (v1 — v2 adds Sinsang columns) |
| `src/knowledge/rules.py` | cost_ratio_gate, market_deviation_gate, season_gate, exclusion predicates |
| `src/db/db_manager.py` | WeeklyWinnerInput DTO + 4 helpers |
| `scripts/verify_weekly_winners.py` | Smoke / sanity verifier |
| `.env` / `.env.example` | KG_TOP_N, SOURCING_RETAIL_THRESHOLD, SOURCING_COST_LIMIT, MARKET_DEVIATION_RATIO |
| `src/tools/platforms/ably_scraper.py` | Pattern reference for sinsang_scraper.py |
| `src/tasks/ably_keyword_scout.py` | Pattern reference for sinsang_search_pass.py |

## Confusing trap to avoid

`WeeklyWinners` хүснэгтэд одоогоор 23 row байна (2026-05-07 smoke test, 9 PASS / 14 REJECT). Эдгээр нь **proxy cost** (`retail × 0.20`)-той тестийн өгөгдөл — бодит winner биш. Phase 2A.0-B-ийн хамт truncate хийнэ:

```sql
DELETE FROM WeeklyWinners WHERE CostSource IS NULL;
-- эсвэл TRUNCATE TABLE WeeklyWinners; (CostSource column нэмэгдсэний дараа)
```

Үүний дараа KnowledgeGate.run() дахин ажиллаж, Sinsang match-тэй row-уудыг real cost-оор үнэлж WeeklyWinners-д бичнэ.

## First 5 commands when resuming in new context

```powershell
# 1. Confirm current state
.\venv\Scripts\python.exe -m scripts.verify_weekly_winners
# Expect: 23 rows (legacy demo, will be truncated in Phase 2A.0-B Sprint 8)

# 2. Read business-knowledge for Sinsang context
notepad docs\business-knowledge\02-SOURCING-PIPELINE.md
notepad docs\business-knowledge\08-AI-AUTOMATION-OPPORTUNITIES.md

# 3. Read existing scraper as pattern reference
notepad src\tools\platforms\ably_scraper.py

# 4. Begin Sprint 6 — P2A0B.1.1 (sinsang_scraper.py) in fresh chat context
# Add env vars first:
notepad .env  # add BRAND_F_SINSANG_USERNAME, BRAND_F_SINSANG_PASSWORD

# 5. (After scraper works) Run first lookup against existing 23 KSR rows to gauge match rate
.\venv\Scripts\python.exe -m src.tasks.sinsang_search_pass --brand F_BRAND --limit 23
```

## Sanity reminder for new agent

- **БҮҮ rename `KnowledgeGate` → `RetailRuleFilter`** — this was a previous mis-pivot. The name + role stays.
- **БҮҮ build `WholesaleScraper` Protocol abstraction** as the first step. Build concrete `SinsangScraper` first; abstract only when adding 도매꾹 OR 1688 (Sprint 9 Branch B).
- **БҮҮ deploy WTS** until at least 1 winner is physically verified profitable (D11 lift gate).
- **Direction is DEMAND-FIRST** (Ably → Sinsang lookup), NOT supply-first.

---

## 🔗 Related docs
- [`CLAUDE.md`](CLAUDE.md) — Code map + commands + conventions (Claude session entry)
- [`PRD.md`](PRD.md) — Vision + success metrics
- [`AGENTS.md`](AGENTS.md) — Detailed agent specs
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — System design
- [`OPERATIONS.md`](OPERATIONS.md) — Server runbook
- [`docs/roadmap-archive.md`](docs/roadmap-archive.md) — Phase 2A → 5 detailed task tables
- [`docs/business-knowledge/`](docs/business-knowledge/) — Business ground truth
- [`docs/README.md`](docs/README.md) — Knowledge base navigation
