# Project: VerCom — Vertical Commerce AI Brain

> **Бүхэл бүтэн мэдлэгийн сан**: `docs/business-knowledge/` доор. Хувийн шийдвэр гаргахаас өмнө уншина уу.

## 1. Vision

VerCom бол Корейн loft fashion vertical commerce-ын **"AI brain layer"** — EzAdmin (захиалга удирдлага) болон Cafe24 MarketPlus (multi-platform listing) зэрэг бэлэн хэрэгслүүдийн **дээр** ажилладаг business intelligence давхарга.

> **NOT**: Ably-ийн scraper буюу listing tool.
> **YES**: Trend detection + sourcing + Korean copywriting + ranking monitoring + decision-making.

## 2. MVP Scope (Phase 1 — 2 weeks)

> **Гол focus**: Stage 1 (5M ₩) → Stage 2 (10M ₩) шилжилтэд анхаарах.
> **Updated 2026-05-01**: Course synthesis-аас rule-based 3 агент нэмэгдсэн (see `10-COURSE-SYNTHESIS.md`).

### Phase 1 — Core (Week 1-2)
1. ✅ **TrendHunter Agent** (Ably-аас) — Best 100 цаг бүрд snapshot, ranking changes-ыг detect
2. ✅ **RankingMonitor Agent** — Нэгэнт listing хийсэн SKU-ийн position-ыг өдөр бүр track хийх
3. ✅ **MSSQL DB** — Time-series ranking snapshots

### Phase 1.5 — Course-driven rule layer (Week 2-3, ⭐ NEW)
4. 🆕 **SourcingFilter** — TrendHunter-ийн output-т brand/detail/sale exclusion layer
   - Rules: `11-BUSINESS-RULES-DB.md §1`
5. 🆕 **PriceProgressionAdvisor** — RankingMonitor-т 2x→4x progression logic
   - Rules: `11-BUSINESS-RULES-DB.md §2`
6. 🆕 **PenaltyGuard** — Ship delay + CS delay warnings (24h SLA + 영업일 3일)
   - Rules: `11-BUSINESS-RULES-DB.md §6`

### Phase 1-д ОРОХГҮЙ (хойшлуулсан)
- ❌ SourcingPro visual match (Phase 2)
- ❌ CopywriterAI (Phase 2)
- ❌ StageTransitionDecider (Phase 2)
- ❌ Бусад платформ Hiver/Lookpin/4910/Smart Store (Phase 2)
- ❌ Cafe24 MarketPlus / EzAdmin integration (Phase 3)
- ❌ Coordi designer (Phase 3)
- ❌ TagAutoManager, CSTemplateResponder (Phase 2-3)
- ❌ TaxStrategyAdvisor, RevenueCoach (Post-MVP)

## 3. Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Language | **Python 3.11+** | Ecosystem |
| Browser Automation | **Playwright + patchright** | Stealth, Korean platform-уудад reliable |
| Database | **MSSQL Express (local)** | Үнэгүй, Korean text-ыг сайн дэмждэг |
| Orchestration | **Plain Python + Win Task Scheduler** | Sequential pipeline дээр CrewAI overkill |
| LLM (Phase 2) | **Claude Opus 4.7 + Gemini 3.1 Pro** | Korean copy + Vision |
| UI | **Streamlit (local)** + Notion sync | Хурдан, simple |

### НЭ хэрэглэх
- ❌ **Google Antigravity** (AI IDE only, runtime биш)
- ❌ **CrewAI / LangGraph** (sequential pipeline-д overkill)
- ❌ **Browser Use SDK** (Playwright-аас илүү utility байхгүй)
- ❌ **Gravity SDK** (тэрхэн зүйл нэр байхгүй)

## 4. Phase Roadmap

```
┌─────────────────────────────────────────────────┐
│  Phase 1 (Week 1-2): "Eyes" — DATA PIPELINE     │
│  TrendHunter + RankingMonitor + DB              │
│  → Зорилго: Ably-ийн өгөгдлийг найдвартай       │
│    татаж DB-д хадгалах, daily snapshot          │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│  Phase 1.5 (Week 2-3): "Filter" — RULES LAYER ⭐│
│  + SourcingFilter (brand/detail/sale reject)    │
│  + PriceProgressionAdvisor (2x→4x formula)      │
│  + PenaltyGuard (ship + CS SLA)                 │
│  → Course-аас гарсан rule-based agents          │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│  Phase 2 (Week 3-5): "Brain" — DECISION LAYER   │
│  + SourcingPro (Sinsang visual match)           │
│  + CopywriterAI (Korean platform-specific)      │
│  + StageTransitionDecider (+ size compression)  │
│  + TagAutoManager ([당일출고] etc)               │
│  + CSTemplateResponder (5 canonical templates)   │
│  + 3 шинэ платформ (Hiver, Lookpin, 4910)       │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│  Phase 3 (Week 6-8): "Hands" — INTEGRATION      │
│  + Cafe24 MarketPlus draft generation           │
│  + EzAdmin order import                         │
│  + Coordi Designer                              │
│  + Streamlit dashboard + Notion sync            │
└─────────────────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────┐
│  Post-MVP: "Strategist" — ADVISORY AGENTS       │
│  + TaxStrategyAdvisor (quarterly)                │
│  + RevenueCoach (monthly tier playbook)         │
│  + PhotoQualityChecker (11-photo standard)      │
└─────────────────────────────────────────────────┘
```

## 5. Success Metrics (Phase 1)

| KPI | Target |
|---|---|
| Ably Best 100 scrape success rate | > 95% |
| Daily ranking snapshot completeness | 100% |
| Captcha/anti-bot bypass success | > 90% (patchright) |
| Time to detect new "Best 100 entrant" | < 2 hours |
| MSSQL DB uptime | 99.9% |
| Зөв orchestrate хийдэг тоо | 24/24 хоног |
