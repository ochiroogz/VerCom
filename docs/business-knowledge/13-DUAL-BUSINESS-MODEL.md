# 13. Dual Business Model — 구매대행 + Vertical Commerce

> **Source:** `docs/business-doc/` scan (나무나 + 미누하 확인증) + 집순이 구매대행 강의.pptx
> **Date:** 2026-05-01
> **Why this matters:** The business is already running a working revenue model (`구매대행`/purchase-agent), and is expanding into a **new revenue model** (`vertical commerce` / 버월프-style). The AI system must serve **both** models, not replace one with the other.

---

## 1. Executive summary

The VerCom project is **not** a greenfield startup. It is an **expansion** of two existing single-brand purchase-agent (구매대행) storefronts into a multi-platform vertical-commerce operation. Both business models will run **in parallel** on the same two brand identities:

| Brand | Korean name | Target | Existing model (LIVE) | New model (PLANNED) |
|-------|-------------|--------|----------------------|---------------------|
| F_BRAND | **나무나** | Women | Naver SmartStore 구매대행 (2025-05-26~) | Ably + Brandi + Zigzag vertical commerce |
| M_BRAND | **미누하** | Men | Coupang + 11번가 구매대행 (2025-04-14~) | Hiver + 4910 + Lookpin + SmartStore |

---

## 2. Model comparison

### Model A — 구매대행 (Chinese purchase agent) — CURRENTLY LIVE

**Source:** `집순이 구매대행 강의.pptx` (business course the owner studied)

- **Inventory:** Zero. Nothing is stocked in Korea.
- **Sourcing:** Taobao / 1688 / Alibaba (China B2B).
- **Flow:**
  1. Lister (human or program) lists ~10,000 Chinese items on Korean marketplace (SmartStore / Coupang / 11st) at `중국가 + 배송대행비 + 수수료(마진)` price.
  2. Order lands → buy item from China → ship to 배송대행 (Chinese forwarder).
  3. 배송대행 inspects + forwards to Korean customer via CJ택배.
  4. Customer receives → 구매확정 → settlement in 1~2 weeks (Coupang is longer, requires 정산일 설정).
- **Margin:** 30%+ possible because 중간 유통 is removed.
- **Pros:** No capital, no warehousing, infinite SKU, failure risk low.
- **Cons:**
  - Slow shipping (7~14 days) → lower CS satisfaction.
  - Returns are painful (return to China via EMS or resell on 당근/중고나라).
  - Margins per unit are thin; must scale SKU count.
  - Korean marketplace rules for 구매대행 sellers are strict (KC 인증 required for some categories, prohibited categories list).
- **Automation need:**
  - 반자동 upload tools (course mentions 바나나비전비, 셀러툴 등).
  - SKU volume target: 10,000 per store (course slide 13).
  - Order routing automation (order → 1688 → 배송대행).

### Model B — Vertical commerce (버월프-style) — PLANNED

**Source:** Notion business knowledge base + 5 YouTube 버월프 courses.

- **Inventory:** Hybrid. 사입 at 신상마켓/동대문 (Korean wholesale) OR drop-ship from 구매대행.
- **Platforms:** Ably, Brandi, Zigzag (women); Hiver, 4910, Lookpin (men).
- **Flow:**
  1. TrendHunter detects a product trending on Ably Best-100 ranking.
  2. SourcingFilter applies rules (brand exclude, detail check, non-sale tag).
  3. Human confirms candidate → register product on vertical with 신상마켓 or 1688 sourcing path.
  4. Platform's own logistics handles fulfillment (Ably does 3PL, Brandi has 하루배송).
  5. Competition is on **ranking position + 후기 + 찜**.
- **Margin:** Higher margin possible via 단독 혜택 (exclusive offers) and brand positioning, but platform commissions (20~30%) reduce net.
- **Automation need (THIS PROJECT'S SCOPE):**
  - Trend detection (TrendHunter).
  - Ranking monitoring (RankingMonitor).
  - Business rule filtering (SourcingFilter).
  - Copy generation (Claude-Opus LLM).
  - Cross-platform listing automation (later phase).

---

## 3. Why both models coexist

The owner realized that **vertical commerce does not replace 구매대행** — they are complementary:

| Dimension | 구매대행 | Vertical |
|-----------|---------|----------|
| Primary revenue today | ✅ YES | ❌ No (planned) |
| Traffic quality | Low (discovery by keyword) | High (curated feeds, trend-driven) |
| Capital required | Low (no sourcing cost) | Medium (사입 if not drop-shipping) |
| SKU volume | Very high (10k+) | Curated (100~500 live) |
| Brand power | Weak | Moderate → strong over time |
| Automation potential | HIGH (listing + order routing) | HIGH (trend detection + copy) |
| Platform examples | SmartStore, Coupang, 11st | Ably, Hiver, Brandi, Zigzag |

→ **Strategic takeaway:** keep 구매대행 running for **cashflow**, grow vertical commerce for **brand equity**, and share logistics/sourcing infrastructure where possible.

---

## 4. Shared infrastructure opportunities

Because both brands run both models, the following resources are shared:

### Sourcing

- **Chinese suppliers** (1688, Taobao) — used by 구매대행 AND by vertical when drop-shipping.
- **배송대행** (forwarder) — single account can service both brands.
- **신상마켓** — used primarily by vertical; shared across both brands.

### Identity layer

- Both brands use the **same business address** (경기도 광주시 오포곡길34번길 23-16 202호).
- Different 사업자등록번호 (857-15-02577 vs 597-67-00579).
- Different owners on record (법인 분리) → accounts, bank books, cards all separate.

### Potential automation shared across models

| Agent | 구매대행 applicability | Vertical applicability |
|-------|-----------------------|------------------------|
| TrendHunter | Optional (trending search keywords) | **Core** |
| SourcingFilter | Optional (filter 10k candidates) | **Core** |
| PriceProgressionAdvisor | **Core** (중국가 → KR 가격 with margin) | **Core** (platform-specific pricing) |
| PenaltyGuard | **Core** (반품률, 품절률 penalties on Coupang/SmartStore) | **Core** (Ably penalties) |
| TagAutoManager | **Core** (keyword density on marketplaces) | **Core** (vertical filters/tags) |
| CSTemplateResponder | **Core** (large CS volume on 구매대행) | **Core** (lower volume but higher stakes) |
| RevenueCoach | Useful | Useful |

→ **6 of 7 post-MVP agents apply to both models.** Building them benefits the whole business, not just vertical.

---

## 5. Project scope revision

### Phase 1 (current) — Vertical pilot on 나무나

- Build TrendHunter / SourcingFilter / RankingMonitor for **나무나** on Ably only.
- The 구매대행 side keeps running manually (existing process); we do not disrupt it.

### Phase 1.5 — Business rule layer

- RuleEngine now serves **both** models (pricing rules, penalty rules, CS rules).

### Phase 2A — Decision/copy layer for vertical

- SourcingCoordinator, CopyGenerator targeting vertical commerce.

### Phase 2B — Multi-brand + multi-model expansion

- Apply vertical agents to **미누하** for Hiver/4910/Lookpin.
- Begin building **구매대행-side automation**:
  - SmartStore/Coupang listing export (10k SKU goal).
  - Order-to-1688 routing agent.
  - 배송대행 waybill tracking.
- Migrate SmartStore (F) and Coupang (M) scraping into the same data model.

### Phase 3+ — Unified commerce OS

- Cross-platform inventory/pricing reconciliation (same SKU on SmartStore + Ably with different price).
- Cross-model profit analytics (compare margin on 구매대행 vs vertical for same product).

---

## 6. Risks specific to dual-model operation

| Risk | Where it bites | Mitigation |
|------|---------------|------------|
| **KC 인증** gap | 구매대행 on categories requiring certification (children, electrical, cosmetics) | Maintain `prohibited_categories` list in RuleEngine per platform |
| **Intellectual property** | 구매대행 lists from 1688 may infringe Korean trademarks | RuleEngine brand-exclude list (already implemented). Extend to image-hash check (Phase 3). |
| **Platform double-listing penalty** | Same SKU on SmartStore (as 구매대행) AND Ably (as vertical) might be flagged | Product model must track `(BrandID, Platform, ProductURL)` uniqueness. Already in schema. |
| **Settlement timing mismatch** | Coupang settles monthly (different 정산일), SmartStore weekly; cashflow planning | PenaltyGuard agent includes 정산 SLA tracking (Phase 2B) |
| **Return routing split** | 반품 from vertical goes to Korean 3PL; 반품 from 구매대행 must go to China | CSTemplateResponder routes by `(BrandID, Model, Platform)` |

---

## 7. What we learned from 집순이 강의 (keyword notes)

Key business moves captured from the course (to encode as RuleEngine rules):

- **10,000 SKU target** per store before expanding to a second store.
- **반자동 upload tools** are the bottleneck — build or buy one for 구매대행 expansion.
- **Sold at least once in 90 days** = auto-list on ESM (옥션+지마켓 combined).
- **Return via 택배 reselling** on 당근/중고나라 is cheaper than EMS back to China.
- **TIP: 중고 글 작성 template**: title mirrors product + condition; body sections 1~6 (reason, condition, price comparison, CTA, 직거래 location, 택배 terms).
- **Chinese seller disputes**: 사입 seller will usually refund without requiring return IF you message politely via 타오바오 채팅.

→ These are encoded as `business_rules` in `11-BUSINESS-RULES-DB.md` (category `cs_returns` + `sourcing`).

---

## 8. Naming convention update

Because both models coexist, every database record must carry a `BusinessModel` flag in addition to `BrandID`:

```
BusinessModel ∈ {'purchase_agent', 'vertical', 'hybrid'}
```

This will be added to `Products` table in Phase 2B (migration script, see `ROADMAP.md`).

Until then, we infer the model from `(BrandID, SourcePlatform)`:
- `(F_BRAND, 'smartstore')` → `purchase_agent`
- `(F_BRAND, 'ably')` → `vertical`
- `(M_BRAND, 'coupang')` → `purchase_agent`
- `(M_BRAND, 'hiver')` → `vertical`

---

## 9. Action items

- [x] Update brand seed with 나무나 / 미누하
- [x] Update `BrandPlatforms` seed with Coupang/11st/SmartStore `Live` states
- [ ] Add `BusinessModel` column to `Products` table (Phase 2B migration)
- [ ] Extend RuleEngine with purchase-agent specific rules (`kc_cert`, `china_sourcing_ip`)
- [ ] Document 구매대행 workflow separately (order routing, forwarder config)
- [ ] Decide: does Phase 1 pilot touch SmartStore at all, or stay pure vertical (Ably)?

---

> **Decision point for owner:** Confirm Phase 1 scope stays vertical-only (Ably/나무나), and that 구매대행 automation is deferred to Phase 2B+. If owner wants immediate 구매대행 support (e.g., auto-listing on SmartStore from 1688), we branch the roadmap.
