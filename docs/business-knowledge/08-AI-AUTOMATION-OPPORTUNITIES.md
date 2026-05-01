# 08 — AI Automation Opportunities (Final Synthesis)

> Бүх судалгааны эцсийн нэгтгэлээр **VerCom AI хаана жинхэнэ value нэмэх вэ?**

---

## 🎯 Зөвхөн дараах "AI Brain Layer"-ыг build хийнэ

### Гэхдээ build НЭ хийх:
- ❌ Order management (EzAdmin аль хэдийнээ)
- ❌ Multi-platform listing distribution (Cafe24 MarketPlus аль хэдийнээ)
- ❌ KakaoTalk bot (anti-spam restrictions)
- ❌ 사입삼촌 automation (physical human node)
- ❌ Photo-shooting (зорилго нь зураг авалт хийхгүй байх)

### Build ХИЙ:
- ✅ **Trend detection layer**
- ✅ **Sourcing intelligence (visual matching)**
- ✅ **Korean copywriting (platform-specific)**
- ✅ **Coordi caption generator**
- ✅ **Stage transition decision engine**
- ✅ **Ranking monitoring + alerting**
- ✅ **CS template + tone**
- ✅ **Pricing optimization**

---

## 📐 Шинэчлэгдсэн Agent Architecture

```
                    ┌──────────────────────────┐
                    │   ORCHESTRATOR (Python)  │
                    │   Win Task Scheduler     │
                    └─────────┬────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┬─────────────────┐
        │                     │                     │                 │
        ▼                     ▼                     ▼                 ▼
┌──────────────┐    ┌──────────────────┐  ┌────────────────┐  ┌─────────────┐
│ TrendHunter  │    │  SourcingPro     │  │ CopywriterAI   │  │ Coord       │
│ (Hourly)     │    │  (On trigger)    │  │ (On trigger)   │  │ Designer    │
│              │    │                  │  │                │  │ (Daily)     │
│ - Ably Best  │───>│ - Sinsang search │─>│ - Smart Store  │  │             │
│ - Hiver Best │    │ - Visual match   │  │ - Hiver        │  │ - Caption   │
│ - 4910 Best  │    │ - Vendor score   │  │ - Lookpin      │  │ - Image var │
│ - Lookpin    │    │ - China prep     │  │ - Ably (emoji) │  │             │
└──────────────┘    └──────────────────┘  └────────────────┘  └─────────────┘
        │                     │                     │                 │
        └─────────────────────┴─────────────────────┴─────────────────┘
                              │
                              ▼
                    ┌──────────────────────────┐
                    │   MSSQL DATABASE         │
                    │   (single source of      │
                    │    truth)                │
                    └─────────┬────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
        ▼                     ▼                     ▼
┌──────────────────┐  ┌─────────────────┐  ┌──────────────────┐
│ RankingMonitor   │  │ StageDecider    │  │ AlertManager     │
│ (Daily 8AM)      │  │ (Daily 9AM)     │  │ (Real-time)      │
│                  │  │                 │  │                  │
│ - Snapshot all   │  │ - Stage 1→2     │  │ - Email/Slack    │
│   SKUs ranking   │  │ - Stage 2→3     │  │ - Notification   │
│ - Velocity calc  │  │ - Risk warning  │  │                  │
└──────────────────┘  └─────────────────┘  └──────────────────┘
                              │
                              ▼
                    ┌──────────────────────────┐
                    │  HUMAN INTERFACE          │
                    │  (Email, Notion          │
                    │   Dashboard, Streamlit)  │
                    └──────────────────────────┘
```

---

## 🤖 Шинэ агентуудын catalog

> **Version 2 (2026-05-01)**: Course ingest-ийн дараа 5 шинэ агент нэмэгдсэн (үл дүгнэлт `10-COURSE-SYNTHESIS.md`).
> Priority labels: **P1** = MVP required, **P2** = MVP+, **P3** = post-MVP.

### 1. **TrendHunter** `P1` (Цаг бүрд)
- 4 платформын Best 100 scrape
- Бараа бүрийн ranking changes-ыг tracking
- DB-руу snapshot
- "New entrant" detect → **SourcingFilter** → SourcingPro

### 2. **SourcingFilter** `P1` ⭐ (Course-аас шинэ, TrendHunter-ийн output filter)
- **Input**: Trending SKU candidates
- **Rules source**: `11-BUSINESS-RULES-DB.md §1 (sourcing.*)`
- **Filters**:
  - `sourcing.exclude.brand` — 브랜드 상품 (어그, 폴로...) REJECT
  - `sourcing.exclude.detailed` — logo/lettering/printing REJECT
  - `sourcing.exclude.sinsang_sale` — "세일" 플래그 REJECT (재고떨이)
  - `sourcing.include.plain_design` — 무지 디자인 + market validated → PASS
- **Output**: CANDIDATE list (RAG context + reasoning logged)
- **LLM**: Gemini 3.1 Flash (bulk classification) + Claude Opus verification

### 3. **SourcingPro** `P1` (SourcingFilter-аас ирсэн PASS-уудад)
- Trend бараагаар Sinsang дотроос **visual search**
- Top 5 vendor candidates суурилуулах
- Цаг хугацаа эсэхийг score-doh (delivery time, vendor reputation)
- "Approve" candidate → CopywriterAI

### 4. **CopywriterAI** `P2` (On approve)
- Бараа нэр (платформ бүрд тохирсон):
  - Smart Store: SEO heavy
  - Hiver: feature + main keyword
  - Lookpin: **"뭉텅이" keyword stuffing** (course-ээс баталгаажуулсан)
  - Ably: short + emoji
- Detail page HTML
- Size chart auto-generation (`stage.3.size_compression` rule apply)

### 5. **CoordiDesigner** `P3` (Daily)
- 1 SKU-аас 5+ coordi caption variations
- Image background variations (background swap)
- Platform тус бүрд тохируулсан caption tone
- **Course insight**: SAME coordi, different backgrounds ONLY (pose change-гүй)

### 6. **RankingMonitor** `P1` (Daily 8AM)
- Бүх миний SKU-ийн ranking ширхэгийг snapshot
- Time-series DB (МSSQL → easy query)
- Velocity calculation (1d, 7d, 30d)

### 7. **PriceProgressionAdvisor** `P1` ⭐ (Course-аас шинэ, RankingMonitor-д integrated)
- **Input**: SKU sales velocity + current price multiplier
- **Rules source**: `11-BUSINESS-RULES-DB.md §2 (pricing.*)`
- **Logic**:
  - 2x → 2.2x → 2.5x → 2.7x → 3x → 4x progression
  - 원가 ≤ 10,000 AND selling_price < 24,800 → **WARN (역마진)**
  - stuck_at_2x (판매 0) → **TRIGGER upsell**
- **Output**: "Pricing lift recommendation" notification per SKU

### 8. **StageTransitionDecider** `P1` (Daily 9AM)
- Stage 1 → 2: 7 өдөр өдөрт 1+ ширхэг (§4 stage.1_to_2)
- Stage 2 → 3: Ranking <100 + 30 өдөр 100+ (§4 stage.2_to_3)
- Downgrade rules: 30 өдрийн 30 ширхэгээс цөөн (§4 stage.downgrade)
- **Course extension**: Stage 3 enter → size compression plan (China L→S/M, 2XL→L/XL)

### 9. **TagAutoManager** `P2` ⭐ (Course-аас шинэ)
- **Input**: Daily ranking + review count + stock level
- **Rules source**: `11-BUSINESS-RULES-DB.md §7 (tag.*)`
- **Triggers**:
  - `[당일출고]` ← daily_sales ≥ 2 AND stock_days ≥ 2
  - `[주문폭주]` ← reviews ≥ 5
  - `[자체제작]` ← continuous_sales ≥ 30d AND 택갈이_done
- **Output**: Listing name update (via EzAdmin API эсвэл Playwright)

### 10. **PenaltyGuard** `P1` ⭐ (Course-аас шинэ, real-time)
- **Input**: Pending shipment list + CS inbox
- **Rules source**: `11-BUSINESS-RULES-DB.md §6 (penalty.*)`
- **Warnings**:
  - Ship delay: `order_age_business_days > 2.5 AND not_shipped` → alert
  - CS delay platform: `셀러톡 age > 6h` → URGENT
  - CS delay in-app: `app_inquiry age > 20h` → WARN
- **Fallback actions**: 대체상품 search, 가송장 (last resort), personal KakaoTalk

### 11. **CSTemplateResponder** `P2` ⭐ (Course-аас шинэ)
- **Input**: Platform CS inquiry
- **Rules source**: `11-BUSINESS-RULES-DB.md §5 (cs.*)`
- **Templates**: 5 canonical (배송 known/unknown, 환불 2 types, 중도취소)
- **Output**: Draft reply → **human review** → send
- **Workflow**: 24h SLA tracker + daily batch refund processing

### 12. **AlertManager** `P1` (Real-time)
- Anomaly detection (sales drop, ranking crash)
- Email + Notion sync
- Daily summary report
- **Course extension**: Penalty-guard эсвэл tag-update хангалтгүй үед escalate

### 13. **TaxStrategyAdvisor** `P3` ⭐ (Course-аас шинэ, quarterly)
- **Input**: Monthly revenue + 과세 유형 + age + region
- **Rules source**: `11-BUSINESS-RULES-DB.md §12 (tax.*)`
- **Suggestions**:
  - 간이 + 사입삼촌 → 현금 대납 rule
  - 청년창업 eligible → 법인 전환 NO
  - 직원 채용 → 프리랜서 vs 정직원 decision
- **Output**: Markdown report → Notion (quarterly)

### 14. **RevenueCoach** `P3` ⭐ (Course-аас шинэ, monthly)
- **Input**: Monthly revenue tier + current activities
- **Rules source**: `11-BUSINESS-RULES-DB.md §13 (tier.*)`
- **Warnings**:
  - `revenue < 5M AND leveraging` → **STOP (inefficient)**
  - `revenue > 100M AND new_products_30d == 0` → stagnation
- **Recommendations**: Tier-specific playbook (직접 vs 위임 vs 원가 협상 vs 확장)

---

## 🛠 Tech Stack (Final)

### Browser Automation
- **Playwright (Python)** — Korean platform-уудад stealth + reliable
- **patchright-python** — anti-bot bypass (Cloudflare, Captcha)
- ❌ Google Antigravity — agent-test environment, not production runtime
- ❌ Browser Use — overhyped, Playwright-аас илүү utility байхгүй

### LLM (Hybrid strategy)
| Use case | Model | Reason |
|---|---|---|
| Korean copywriting | **Claude Opus 4.7** | Multilingual эрх дээр #1 |
| Visual matching | **Gemini 3.1 Pro** | Multimodal #1, free tier (Google AI Studio) |
| Bulk trend analysis | **Gemini 3.1 Flash** | Хямд, хурдан |
| Decision engine | **GPT-5.5** | Reasoning superior |

### Orchestration
- **Plain Python + Windows Task Scheduler** (MVP-д)
- DB Status column = checkpoint mechanism
- ❌ CrewAI / LangGraph — overkill for MVP, sequential pipeline-д хэрэггүй

### Database
- **MSSQL (Express edition)** — Local, free
- Time-series indexing for ranking snapshots
- Schema-ийг өргөтгөх — coordi log, planning event tracking

### UI / Reporting
- **Streamlit dashboard** — Local web UI
- **Notion API sync** — Daily reports auto-publish
- **Email** — Critical alerts

### Integrations (Read-only first)
- **EzAdmin** — CSV export (no API needed initially)
- **Cafe24 MarketPlus** — Playwright UI automation (or CSV)
- **KakaoTalk** — Manual copy-paste (no bot)

---

## 📋 MVP Roadmap (3 weeks)

### Week 1: Foundation
- [x] Project structure ✅
- [x] db_manager.py ✅
- [x] Initial ably_scraper.py ✅
- [ ] **Refactor**: Replace Gravity placeholder with Playwright
- [ ] Schema extension: ranking_snapshots, coordi_log, planning_events

### Week 2: Core Agents
- [ ] TrendHunter (4 platform scraping)
- [ ] SourcingPro (Sinsang visual search via Gemini Vision)
- [ ] CopywriterAI (Claude Opus, platform-specific prompts)
- [ ] RankingMonitor (daily snapshots)

### Week 3: Decision + UX
- [ ] StageTransitionDecider
- [ ] AlertManager (Email + Notion)
- [ ] Streamlit dashboard
- [ ] Win Task Scheduler setup

### Week 4+ (post-MVP)
- CoordiDesigner
- PriceOptimizer
- CS responder
- Cafe24 MarketPlus integration

---

## 🎯 Success Metrics

| KPI | MVP target | Stage 2 target |
|---|---|---|
| Trend detection latency | < 2 hour | < 30 min |
| Sourcing match accuracy | > 70% | > 90% |
| Copy generation time/SKU | < 60s | < 30s |
| Ranking snapshot completeness | 100% | 100% |
| Stage transition false positive | < 20% | < 5% |
| Time saved per day | 2 hours | 6 hours |
| Total monthly revenue impact | +20% | +50% |
