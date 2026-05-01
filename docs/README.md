# 📚 VerCom Knowledge Base

> **Зорилго**: AI agents болон хүмүүст зориулсан цорын ганц ground truth мэдлэгийн сан.
> Код бичихээс өмнө, decision хийхээс өмнө **ЭНД** хайна.

---

## 🗂 Folder map

```
docs/
├── README.md                          ← Та одоо энд байна
├── business-knowledge/
│   ├── 00-OVERVIEW.md                 ← Ерөнхий тойм (START HERE)
│   ├── 01-BUSINESS-MODEL.md           ← "No-photo automation" загвар
│   ├── 02-SOURCING-PIPELINE.md        ← Sinsang + Хятад + 사입삼촌
│   ├── 03-PLATFORM-MATRIX.md          ← 7 платформын онцлог
│   ├── 04-INVENTORY-RISK-MODEL.md     ← 2-size trick
│   ├── 05-TOP-EXPOSURE-PLAYBOOK.md    ← 코디 + 기획전 стратеги
│   ├── 06-EXISTING-TOOLS.md           ← EzAdmin, Cafe24 MarketPlus...
│   ├── 07-REVENUE-TIERS.md            ← 5M → 10M → 30M → 100M
│   ├── 08-AI-AUTOMATION-OPPORTUNITIES.md ← Agent catalog (updated!)
│   ├── 09-NEW-ARCHITECTURE-PROPOSAL.md   ← Эцсийн архитектур
│   ├── 10-COURSE-SYNTHESIS.md         ← ⭐ 5 видеоны нэгтгэл (NEW)
│   ├── 11-BUSINESS-RULES-DB.md        ← ⭐ Structured rules (RAG-ready)
│   ├── 12-MULTI-BRAND-ARCHITECTURE.md ← ⭐ 나무나 + 미누하 multi-tenant design
│   ├── 13-DUAL-BUSINESS-MODEL.md      ← ⭐ 구매대행 + Vertical commerce merge
│   └── BRAND-SETUP-CHECKLIST.md       ← 🔒 Secure onboarding (3-tier)
└── course-transcripts/
    ├── 6-HgES-4MJw__...md (W1)        ← Foundation + CS + Pricing
    ├── xEvKJ5YWNRo__...md (W2)        ← EzAdmin + Photo workflow
    ├── 6lNLvhy8H4k__...md (W3)        ← Platform upload + Exposure
    ├── 7i0baUEWFhg__...md (W4)        ← Penalty + Tax + Scaling
    ├── KyMakuR0bp4__...md (W4 Q&A)    ← Clarifications
    └── _index/                        ← FAISS vector DB (256 chunks)
        ├── embeddings.jsonl
        ├── vector_store.faiss
        └── vector_store_meta.json
```

---

## 🎯 Уншаж эхлэх хамгийн зөв зам

### Шинэ хамтрагч (хүн)
1. `00-OVERVIEW.md` — 10 минут
2. `12-MULTI-BRAND-ARCHITECTURE.md` — 10 минут (2 brand context: 나무나 + 미누하)
3. `13-DUAL-BUSINESS-MODEL.md` — 10 минут (구매대행 vs vertical)
4. `10-COURSE-SYNTHESIS.md` — 20 минут (course-ийн шинэ insights)
5. `11-BUSINESS-RULES-DB.md` — 15 минут (actionable rules)
6. `08-AI-AUTOMATION-OPPORTUNITIES.md` — 15 минут (agent catalog)
7. `PRD.md` + `AGENTS.md` + `ROADMAP.md` (project root) — 15 минут

### AI agent (LLM)
- System prompt-д load хийх: `11-BUSINESS-RULES-DB.md` (rule engine)
- RAG query: FAISS index (`course-transcripts/_index/`)
- Decision-making: `10-COURSE-SYNTHESIS.md` + rules

---

## 🔍 Semantic search (course content)

```powershell
# Шууд хайлт
.\venv\Scripts\python.exe -m scripts.ingest_video.search "배송 지연 대응" --top 3

# Жишээ queries
.\venv\Scripts\python.exe -m scripts.ingest_video.search "pricing multiplier for low cost" --top 5
.\venv\Scripts\python.exe -m scripts.ingest_video.search "Ably 코디 구좌 활용" --top 3
.\venv\Scripts\python.exe -m scripts.ingest_video.search "간이과세자 세금 절감" --top 3
```

**Output**: Top-K chunks with source video + timestamp + frame description.

---

## 🆕 Recent updates

| Date | Change |
|---|---|
| 2026-05-01 | ⭐ Course ingest complete (5 videos, 256 chunks) |
| 2026-05-01 | `10-COURSE-SYNTHESIS.md` created — merged course + Notion |
| 2026-05-01 | `11-BUSINESS-RULES-DB.md` created — structured rule DB |
| 2026-05-01 | `12-MULTI-BRAND-ARCHITECTURE.md` + `BRAND-SETUP-CHECKLIST.md` — multi-tenant scaffold |
| 2026-05-01 | Brand names confirmed from `business-doc/`: **나무나** (Women) + **미누하** (Men) |
| 2026-05-01 | `13-DUAL-BUSINESS-MODEL.md` — 구매대행 + vertical parallel model documented |
| 2026-05-01 | `src/knowledge/brand_assets.py` — logo/cert path resolver + 12 tests |
| 2026-05-01 | `03-PLATFORM-MATRIX.md` засвар: **"Ably 셀러스"** (not 파트너스) |
| 2026-05-01 | `05-TOP-EXPOSURE-PLAYBOOK.md` засвар: coordi reuse rule (BG only) |
| 2026-05-01 | `08-AI-AUTOMATION-OPPORTUNITIES.md` — 5 шинэ агент нэмсэн |
| 2026-04 | Initial Notion research → 00-09 docs |

---

## 🧠 Бидний жинхэнэ хамрах хүрээ

> Энэ төсөл нь **"Ably scraper"** биш. Кодон commerce-ийн **бүхэл бүтэн AI brain** юм.

**12-14 агент catalog**, үүнээс:
- **Phase 1 (done)**: TrendHunter, RankingMonitor
- **Phase 1.5 (next)**: SourcingFilter, PriceProgressionAdvisor, PenaltyGuard
- **Phase 2-3**: SourcingPro, CopywriterAI, StageDecider, TagManager, CSResponder...
- **Post-MVP**: TaxStrategyAdvisor, RevenueCoach, PhotoQualityChecker

---

## 🤝 Contribution protocol

Шинэ мэдлэг оруулах тохиолдолд:
1. Эх сурвалжийг тодорхой заах (Notion link, course timestamp, web URL)
2. Зөвхөн **actionable** (if-then) rules-ийг `11-BUSINESS-RULES-DB.md`-д нэмэх
3. Багш эх хүнтэй **conflict** байгаа бол course timestamp-аар resolve
4. Шинэ ingest batch-ын дараа FAISS index rebuild хийх
