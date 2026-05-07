# 🗺 VerCom Roadmap Archive — Phase 2A onwards (detail)

> Үндсэн [`ROADMAP.md`](../ROADMAP.md)-аас **active phases (0, 1, 1.5)**-ыг үлдээж,
> Phase 2A-аас цааш **дэлгэрэнгүй task table**-ыг энд нүүлгэв (token-ыг хэмнэхийн тулд).
> Phase 2A эхлэх үед энэ файлыг эргэн нээж, дараагийн phase-ийг үндсэн ROADMAP-руу буцаагаарай.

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
