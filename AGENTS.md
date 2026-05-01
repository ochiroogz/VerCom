# Agents & Tasks (Phase 1 MVP)

> **Бизнесийн контекст**: `docs/business-knowledge/08-AI-AUTOMATION-OPPORTUNITIES.md`-аас нарийвчлал

## Phase 1 Agents

### 1. TrendHunter Agent
**Зорилго**: Ably-ийн "Best 100" жагсаалтыг цаг бүрд snapshot хийж, шинэ entrant-уудыг detect.

**Frequency**: Цаг тутамд 1 удаа (Win Task Scheduler)

**Inputs**:
- Ably best URL: `https://m.a-bly.com/category/best`
- Категори жагсаалт: `["전체", "원피스", "상의", "하의", "아우터"]` (.env-аас)

**Outputs (DB-руу)**:
- `RankingSnapshots` хүснэгт — position бүр snapshot
- `Products` хүснэгт — шинэ entrant-ыг auto-insert with status='Spotted'

**Tools**:
- `tools/platforms/ably_scraper.py` (Playwright + patchright)
- `db.db_manager` (upsert_product_by_url, write_snapshot)

**Decision Logic**:
```python
for product in best_100:
    snapshot = create_snapshot(product, position, category, now)
    db.insert_ranking_snapshot(snapshot)
    
    if not db.product_exists(product.url):
        db.insert_product(product, status='Spotted')
        log.info(f"NEW ENTRANT detected: {product.name}")
    else:
        # Position change tracking
        prev = db.last_snapshot(product.url, hours=24)
        if prev and abs(prev.position - position) >= 10:
            log.info(f"BIG MOVE: {product.name} {prev.position}→{position}")
```

---

### 2. RankingMonitor Agent
**Зорилго**: Бидний өөрсдийн listing хийсэн SKU-ийн position-ыг өдөр бүр track хийх.

**Frequency**: Өдөр бүр 8:00 AM (Win Task Scheduler)

**Inputs**:
- DB-аас `Products WHERE Status IN ('Listed', 'Tracking')`
- Категори бүрд hourly snapshot буюу daily aggregation

**Outputs**:
- `RankingSnapshots` хүснэгт — миний бараа бүрийн position
- Velocity metric (1-day, 7-day, 30-day moving averages)
- Email alert: ranking >50 position drop эсвэл sales drop

**Tools**:
- `tools/platforms/ably_scraper.py` (search by product URL/SKU)
- `db.db_manager` (write_snapshot, calculate_velocity)
- `tools/integrations/email_sender.py` (alerts)

---

## Phase 1 Cross-Cutting Concerns

### Anti-Bot Strategy
- **patchright-python** — undetected Playwright fork
- User data persistence (`./browser_data/`)
- Random delays (1-3 секунд между actions)
- Korean Accept-Language header
- Хэрэв captcha гарвал → email notification, manual intervention хүсэх

### Login Strategy
- Эхэндээ login заавал шаардлагагүй (Ably Best public)
- Хэрэв шаардлагатай бол manual login → cookies хадгалах → дараагийн runtime ашиглах

### Rate Limiting
- 1 request / 2 seconds (Ably-руу friendly)
- Daily quota: max 1000 requests
- Backoff: exponential retry (tenacity)

### Logging
- `loguru` — structured JSON logs
- DB `SystemLogs` хүснэгт — INFO/ERROR/CRITICAL
- File rotation: daily, keep 30 days

---

## Phase 1.5 Agents (⭐ Course-driven rule layer)

> **Гарал үүсэл**: 버월프 курсын 5 видеоны ингест-аас (May 2026).
> **Rules source**: `docs/business-knowledge/11-BUSINESS-RULES-DB.md`

### 3. SourcingFilter Agent
**Зорилго**: TrendHunter-ийн "Best 100" output-оос sourcing-д **тохиромжгүй** бүтээгдэхүүнийг шалгаж хасна.

**Frequency**: TrendHunter-ийн дараа шууд (chained trigger)

**Rules** (from `11-BUSINESS-RULES-DB.md §1`):
- `sourcing.exclude.brand` — 브랜드 상품 (어그, 폴로, 라코스테...) → REJECT
- `sourcing.exclude.detailed` — logo/lettering/printing → REJECT
- `sourcing.exclude.sinsang_sale` — Sinsang "세일" 태그 → REJECT
- `sourcing.include.plain_design` — 무지 + market-validated → PASS

**Outputs**:
- Products.status-ийг update: `Spotted → Candidate` (PASS) эсвэл `Spotted → Rejected` (reason)
- RejectionLog table (шалгах боломжтой)

**LLM usage**:
- Gemini 3.1 Flash (bulk classification, низкий зардал)
- Clau- дOpus verification зөвхөн borderline case-д

---

### 4. PriceProgressionAdvisor Agent
**Зорилго**: Миний SKU-ийн sales velocity-г мониторлож, **2x → 4x progression formula**-д тулгуурласан pricing lift recommendations үүсгэнэ.

**Frequency**: RankingMonitor-ийн дараа ажиллана (Daily 8:15 AM)

**Rules** (from `11-BUSINESS-RULES-DB.md §2`):
- `pricing.step.1-6` — 2.0x → 2.2x → 2.5x → 2.7x → 3.0x → 4.0x
- `pricing.min_low_cost` — cost ≤ 10,000 → min 24,800 (역마진 warn)
- `pricing.stuck_at_2x` — 판매 0 + 2x price → upselling trigger

**Outputs**:
- Email digest: "Today's price lift candidates" (Korean + English)
- Notion database update (product → suggested_price)

---

### 5. PenaltyGuard Agent
**Зорилго**: 배송 지연 + CS 지연 페널티-г preempt хийх — 24h SLA + 영업일 3일 ruleтой нийцэх.

**Frequency**: 4 цаг тутамд (Win Task Scheduler)

**Rules** (from `11-BUSINESS-RULES-DB.md §6`):
- `penalty.ship_delay.check` — `order_age_business_days > 2.5 AND not_shipped` → WARN
- `penalty.ship_delay.act` — day 3 → execute: 대체상품 / 가송장 / personal contact
- `penalty.cs_delay.platform_talk` — `셀러톡 age > 6h` → URGENT
- `penalty.cs_delay.in_app` — `app_inquiry age > 20h` → WARN

**Inputs**:
- EzAdmin CSV export (pending shipments) — Phase 2 connector
- Platform CS inbox scraping (Phase 2)
- **Phase 1.5-д**: Manual CSV upload эсвэл API placeholder

**Outputs**:
- Email alert (by severity)
- Notion "Penalty Risk" dashboard
- DB: `PenaltyWarnings` table

---

## Phase 2 Preview (Course-ээр өргөтгөсөн)

- **SourcingPro**: Sinsang Market visual search via Gemini Vision
- **CopywriterAI**: Claude Opus, platform-specific Korean naming + SEO (룩핀 "뭉텅이" format)
- **StageTransitionDecider**: Sinsang → China transition (2-size trick + tag removal)
- **TagAutoManager** ⭐: [당일출고]/[주문폭주]/[자체제작] auto-tagging
- **CSTemplateResponder** ⭐: 5 canonical template replies (24h SLA)

(Дэлгэрэнгүй: `docs/business-knowledge/08-AI-AUTOMATION-OPPORTUNITIES.md`)
