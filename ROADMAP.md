# 🗺 VerCom Execution Roadmap

> **Version**: 2026-05-01 v2 (multi-brand pivot нэмэгдсэн)
> **Context**: Ганц хүн, локал Windows PC дээр ажиллаж байна. **2 company** — `F_BRAND` = **나무나** (Women's) + `M_BRAND` = **미누하** (Men's). MSSQL localhost, Claude+Voyage API идэвхтэй, Ably гол pilot платформ.
> **Гол стратеги**: **Pilot 나무나 first**, дараа 미누하 рүү scale. Multi-brand infrastructure эхнээс бэлэн.
> **⚠️ Current state reality (2026-05-01)** — 2 brand аль хэдийн revenue үүсгэж байна:
> - **나무나** — Naver SmartStore LIVE 2025-05-26-с (구매대행 model)
> - **미누하** — Coupang LIVE 2025-04-14-с + 11번가 (구매대행 model)
> → Энэ roadmap нь **vertical commerce expansion**-ийг төлөвлөж байна. Одоогийн 구매대행 business-ийг **disrupt хийхгүй**. Dual-model details: [13-DUAL-BUSINESS-MODEL.md](docs/business-knowledge/13-DUAL-BUSINESS-MODEL.md).
> **Голчлох зарчим**: "Build нэгхэн зүйл → production-д 1 долоо хоног ажиллуул → дараагийнх руу шилж." (Premature feature build НЭ)

---

## 📊 Overall Timeline (12 долоо хоног / 3 сар)

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Phase 0  │ 1 өдөр    │ Preflight + Multi-brand setup (2 brands seeded)  │
│ Phase 1  │ 1 долоо   │ Pilot: 나무나 (Women) Ably go-live               │ ← Одоо энд
│ Phase 1.5│ 2 долоо   │ 나무나 rule layer (Sourcing + Price + Penalty)   │
│ Phase 2A │ 2 долоо   │ 나무나 decision layer (Stage + Tag + CS)         │
│ Phase 2B │ 3 долоо   │ ⭐ 미누하 activation: Hiver + 4910 + scale       │
│ Phase 3  │ 3 долоо   │ Integration (Sinsang + Cafe24) — both brands     │
│ Phase 4  │ 1 долоо   │ Dashboard (per-brand + consolidated)             │
│ Phase 5  │ (ongoing) │ Post-MVP advisory + 미누하 expansion             │
└─────────────────────────────────────────────────────────────────────────┘
```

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

## Phase 1.5b — PriceProgressionAdvisor (4 өдөр)

| ID | Task | Est. |
|---|---|---|
| P15b.1 | `src/agents/price_advisor.py` бичих | 3h |
| P15b.2 | Sales velocity calculation (DB-аас 7/30 day rolling) | 2h |
| P15b.3 | Daily email: "Today's price lift candidates" | 1h |
| P15b.4 | Notion sync (optional): SKU → suggested_price table | 2h |
| P15b.5 | Live 7 day run — human decision recording | 7d (passive) |

**Input data нь одоогоор Ably public-оос гардаггүй** (өөрийн sales data). Тиймээс:
- **Phase 1.5-д**: Placeholder — static mock sales data + Ably public ranking proxy (ranking ↑ → sales ↑ approximation)
- **Phase 3-д**: EzAdmin CSV import-аас бодит sales data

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

# 🧠 Phase 2A — Decision Layer (2 долоо хоног)

**Зорилго**: Rule-based agents-уудыг Phase 1.5-ийн үндсэн дээр өргөжүүлэх. Human-in-the-loop workflow-уудыг нэвтрүүлэх.

### Deliverables
- StageTransitionDecider (Stage 1→2→3 рекоммендац)
- TagAutoManager ([당일출고]/[주문폭주]/[자체제작])
- CSTemplateResponder (5 template skeleton)
- Notion sync layer (human review queue)

### Tasks

| ID | Task | Priority | Est. |
|---|---|---|---|
| P2a.1 | StageTransitionDecider agent | P1 | 6h |
| P2a.2 | `StageTransitions` хүснэгт schema | P1 | 1h |
| P2a.3 | TagAutoManager agent (recommend-only, live update нь Phase 3) | P2 | 4h |
| P2a.4 | CSTemplateResponder (CSV of inquiries → drafts) | P2 | 6h |
| P2a.5 | Notion sync module (daily digest → Notion page) | P2 | 4h |
| P2a.6 | Human approval flow: Notion checkbox → DB status update | P2 | 3h |
| P2a.7 | LLM budget tracker (Claude/Gemini token counting) | P1 | 2h |

### Automation hooks (daily)
```
08:00 → RankingMonitor (existing)
08:15 → PriceProgressionAdvisor
08:30 → StageTransitionDecider
09:00 → TagAutoManager (recommend only)
09:30 → Daily Notion digest publish
```

### Risks
- **LLM drift**: Claude Opus Korean generation нь кэмпэйний тоотой хамт style өөрчлөгдөж байна. Golden test suite хэрэгтэй.
- **Notion rate limit**: 3 req/sec. Batch update + exponential backoff.

---

# 🌐 Phase 2B — 미누하 Activation + Multi-Platform (3 долоо хоног)

**Зорилго**: **미누하 (M_BRAND, Men's)**-ийн vertical commerce route-ийг идэвхжүүлж, 나무나-д шинэ платформ нэмэх. Агентуудыг multi-brand mode-д refactor.

### Pre-requisites (gated by M2 from 나무나)
- [ ] 나무나 Phase 1.5 бүрэн live
- [ ] 나무나 Ably Rule engine accuracy ≥ 90%
- [ ] 미누하 Hiver 셀러 신청 approved
- [ ] **[NEW]** 미누하 Coupang scraper POC (optional — 구매대행 side optimization)

### Platform priority — 미누하 first (men expansion)

| # | Platform | Brand | Шалтгаан |
|---|---|---|---|
| 1 | **하이버 (Hiver)** | M (Men) | Men's entry — course W2 order |
| 2 | **4910** | M (Men) | Second men platform |
| 3 | **지그재그 (Zigzag)** | F (Women expansion) | 직진배송 data value |
| 4 | **브랜디 (Brandi)** | F (Women expansion) | 하루배송 data |
| 5 | **룩핀 (Lookpin)** | M (Men, optional) | Strict entry, SEO-based |

### Sub-phases

## Phase 2B.1 — Agent multi-brand refactor (3 өдөр)

미누하-ийг нэмэхийн өмнө код multi-brand-aware болгох.

| ID | Task | Est. |
|---|---|---|
| P2b.ref.1 | `src/knowledge/brands.py` — BrandContext dataclass + loader | 2h |
| P2b.ref.2 | `TrendHunter` — `--brand` CLI flag + brand-scoped queries | 3h |
| P2b.ref.3 | `RankingMonitor` — brand filter | 2h |
| P2b.ref.4 | `SourcingFilter` — brand context (rule engine signature change) | 2h |
| P2b.ref.5 | `tasks/` entry points — `--brand` param proliferate | 1h |
| P2b.ref.6 | Win Task Scheduler — duplicate tasks per brand + offset | 2h |
| P2b.ref.7 | Unit tests — multi-brand fixture, backward compat default | 3h |

**Acceptance**: 39 тест + 10 шинэ multi-brand тест бүгд pass.

## Phase 2B.2 — 미누하 Hiver scraper (4 өдөр)

| ID | Task | Est. |
|---|---|---|
| P2b.m.1 | Hiver DOM selector map (Chrome DevTools) | 3h |
| P2b.m.2 | `src/tools/platforms/hiver_scraper.py` | 8h |
| P2b.m.3 | Dry-run 50 бараа manual review | 2h |
| P2b.m.4 | TrendHunter Hiver route | 1h |
| P2b.m.5 | 3 өдрийн burn-in | passive |

## Phase 2B.3 — 미누하 4910 scraper (4 өдөр)

Similar to 2B.2 but 4910-д.

## Phase 2B.4 — 나무나 expansion (Zigzag, Brandi) (4 өдөр)

| ID | Task | Est. |
|---|---|---|
| P2b.f.1 | Zigzag scraper | 8h |
| P2b.f.2 | Brandi scraper | 8h |
| P2b.f.3 | 직진배송/하루배송 trigger rules нэмэх (§3 rules-д) | 2h |

### Deliverable
7 платформ (Ably+Zigzag+Brandi для F + Hiver+4910 для M) × 5 category × 24h × 7d = **~5880 snapshot cycles/week** stable (brand-scoped).

### M4 gate
- [ ] 미누하 Hiver + 4910 тасралтгүй 7 хоног
- [ ] 나무나 Ably + Zigzag + Brandi тасралтгүй 7 хоног
- [ ] Captcha intervention rate < 2% per day per platform
- [ ] `BrandID` data integrity: 100% всех rows оноогдсон

---

# 🔗 Phase 3 — Integration (3 долоо хоног)

**Зорилго**: Real-world operational data-руу холбогдох — EzAdmin, Cafe24 MarketPlus, Sinsang.

## Phase 3A — EzAdmin integration (1 долоо хоног)

Энэ хамгийн өндөр value integration — sales data-г жинхэнэ хэлбэрээр оруулна.

| ID | Task | Est. |
|---|---|---|
| P3a.1 | EzAdmin CSV format survey (하루 export filename spec) | 2h |
| P3a.2 | `src/tools/integrations/ezadmin_csv.py` loader | 4h |
| P3a.3 | `Orders` + `OrderLines` хүснэгт (new schema) | 2h |
| P3a.4 | Daily CSV auto-watch (Windows FileSystemWatcher) | 3h |
| P3a.5 | PriceAdvisor → бодит sales data-д шилжих | 2h |
| P3a.6 | PenaltyGuard → бодит order list-д шилжих | 2h |
| P3a.7 | RevenueTracker daily rollup (tier alert) | 3h |

## Phase 3B — Sinsang visual search (1 долоо хоног)

| ID | Task | Est. |
|---|---|---|
| P3b.1 | Sinsang Market login flow (Playwright + manual cookie save) | 4h |
| P3b.2 | Sinsang search by image (Gemini Vision API) | 6h |
| P3b.3 | SourcingPro agent (trend → Sinsang match → top 5 vendors) | 6h |
| P3b.4 | Vendor reputation scoring (historical deliveries) | 4h |
| P3b.5 | Human review queue (Notion) | 3h |

## Phase 3C — Cafe24 MarketPlus (1 долоо хоног)

| ID | Task | Est. |
|---|---|---|
| P3c.1 | Playwright login + session persist | 3h |
| P3c.2 | Listing draft generator (CopywriterAI output → MarketPlus field mapping) | 6h |
| P3c.3 | Human **approve before publish** (one-click flow) | 4h |
| P3c.4 | Detail page HTML injection (Smart Store → MarketPlus copy) | 4h |

### M5 gate
- [ ] 1 долоо хоног EzAdmin CSV автоматаар оруулж байна
- [ ] PenaltyGuard бодит order-оор 1 удаа CRITICAL хальтирч үнэн зөв таньсан
- [ ] 3 SKU Sinsang visual match хийгээд зөв vendor санал болгосон
- [ ] 1 SKU Cafe24 MarketPlus-руу draft listing үүссэн (хүн approve хийсэн)

---

# 📊 Phase 4 — Dashboard & Reporting (1 долоо хоног)

**Зорилго**: Бүх data single pane of glass-д нэгтгэх.

### Deliverables
- Streamlit local dashboard (`streamlit run app.py` → localhost:8501)
- Notion daily digest publisher
- Weekly email summary (Sunday 9:00 AM)

### Views

| Tab | Content |
|---|---|
| 📈 Trends | Ably Best 100 live + 24h movers |
| 🎯 My SKUs | My listed products + ranking + price + tag suggestions |
| 🚨 Alerts | Penalty warnings + rejection log |
| 🧪 Rules | Rule evaluation audit trail (rejected candidates with reasons) |
| 💰 Revenue | Daily revenue (from EzAdmin) + tier progression |
| 📝 Logs | SystemLogs filter + search |

### Tasks

| ID | Task | Est. |
|---|---|---|
| P4.1 | `app.py` with 6 tabs | 12h |
| P4.2 | Notion DB: "VerCom Daily Digest" | 2h |
| P4.3 | Daily publisher task (Win Scheduler) | 2h |
| P4.4 | Weekly email (matplotlib chart PNGs) | 4h |

---

# 🚀 Phase 5 — Post-MVP Advisory Agents (ongoing)

**Зорилго**: Бизнесийн дараагийн түвшний зөвлөмж — tax, revenue coaching, photo QA.

### Backlog (priority queue)

1. **TaxStrategyAdvisor** — Quarterly tax optimization zөвлөмж
2. **RevenueCoach** — Monthly tier playbook reminder
3. **PhotoQualityChecker** — Claude Vision-аар 11-photo стандартыг шалгана
4. **CoordiDesigner** — Stable Diffusion-аар background variation
5. **ChatGPT agent API** — Ably/Hiver CS inbox live integration (Phase 6)

---

# 📅 4-долоо-хоногийн Sprint Plan (Phase 0-1.5)

Дараагийн 4 долоо хоногийн concrete action plan:

## Sprint 1 (Энэ долоо хоног, 5월 1-7)
**Focus**: Preflight + data pipeline live

| Day | Task | Output |
|---|---|---|
| Mon | P0.1-P0.8 preflight | Environment verified |
| Tue | P1.5 Win Task Scheduler | Hourly task running |
| Wed | P1.3 smoke test live | First 10 snapshots in DB |
| Thu | P1.7 email alerts | Test alert received |
| Fri | P1.8 retry policy | Code merged |
| Sat-Sun | Passive monitoring | 48h burn-in |

**Sprint 1 gate**: M1 partial — 2 өдрийн snapshot completeness ≥ 95%

## Sprint 2 (5월 8-14)
**Focus**: SourcingFilter activation

| Day | Task | Output |
|---|---|---|
| Mon | P15a.1 dry-run 50 samples | Accuracy baseline |
| Tue | P15a.2 brand list expansion | Updated exclusion list |
| Wed | P15a.3 chained call | Integrated pipeline |
| Thu-Fri | P15a.5 daily digest | Email working |
| Sat | M2 gate manual review | Go/no-go decision |
| Sun | Docs + retro | Sprint review |

## Sprint 3 (5월 15-21)
**Focus**: PriceProgressionAdvisor

| Day | Task | Output |
|---|---|---|
| Mon-Tue | P15b.1-2 agent + velocity calc | Working agent |
| Wed | P15b.3 daily email | Report visible |
| Thu | P15b.4 Notion sync | Dashboard entry |
| Fri-Sun | Live burn-in | 3 day data |

## Sprint 4 (5월 22-28)
**Focus**: PenaltyGuard skeleton + M2 final

| Day | Task | Output |
|---|---|---|
| Mon-Wed | P15c.1-5 all penalty tasks | Mock CSV flow |
| Thu | Integration test | 3 scenario pass |
| Fri | Sprint retro + Phase 2 plan | M2 gate passed |
| Sat-Sun | Documentation + cleanup | ROADMAP updated |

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

# 🔒 Locked Decisions (2026-05-01)

| # | Decision | Choice | Implication |
|---|---|---|---|
| D1 | Email provider | **None** — console log only | `EMAIL_ENABLED=false`. Alerts зөвхөн `logs/` + `SystemLogs` table-д |
| D2 | Cloud backup | GitHub private (default) | Git push schedule (weekly) |
| D3 | Power strategy | **Always-on PC** | Sleep disabled, High Performance power plan |
| D4 | Notion workspace | Personal (default) | MCP already connected |
| D5 | Phase 2B first platform | **Zigzag** (나무나 expansion) | Brandi → Hiver → 4910 → Lookpin order |
| D6 | EzAdmin integration | **Delay** until 40-50 orders/day | Phase 3A пuysh to Phase 4+; mock CSV fallback |
| D7 | CS template tone | Mixed (per template, default) | CSResponder to be revisited in Phase 2A |
| **D8** | **Multi-brand setup** | **2 companies** (Men + Women) | DB schema multi-tenant from day 1 |
| **D9** | **Pilot brand** | **나무나 (Women's)** | Ably first; Men (Hiver) added Phase 2B |
| **D10** | **미누하 activation** | **After 나무나 M2 gate passes** | Typically week 5-6 |

---

# ✅ Next immediate action (today)

**Recommended**: Sprint 1, Day 1 = Phase 0 preflight бүрэн гүйцэтгэх.

```powershell
# 1. Venv + packages
py -3.12 -m venv venv-core
.\venv-core\Scripts\pip install -r requirements.txt
.\venv-core\Scripts\playwright install chromium

# 2. MSSQL smoke test
.\venv-core\Scripts\python.exe -c "from src.db import get_db; print(get_db().fetch_one('SELECT @@VERSION'))"

# 3. Schema
sqlcmd -S localhost -E -d VerCom -i DATABASE_SCHEMA.sql

# 4. Ably scraper smoke test
.\venv-core\Scripts\python.exe -m src.tools.platforms.ably_scraper --limit 5
```

Эдгээр 4 commands амжилттай бол M0 pass — Sprint 1 Day 2-руу орно.

---

## 🔗 Related docs
- `PRD.md` — Vision + success metrics
- `AGENTS.md` — Detailed agent specs
- `ARCHITECTURE.md` — System design
- `docs/business-knowledge/` — Business ground truth
- `docs/README.md` — Knowledge base navigation
