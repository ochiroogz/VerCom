# 11 — Business Rules Database (RAG-ready)

> **Зорилго**: AI агентууд decision logic хийхэд **ground truth rules**-ийг load хийх нэгдсэн эх сурвалж.
> **Формат**: Structured Markdown tables (parseable + readable). Хэрэв YAML/JSON хэрэгтэй бол `tools/rules_loader.py`-аар convert хийнэ (to be built).
> **Rule ID naming**: `<category>.<rule_name>` (e.g., `pricing.progression_step`)
> **Updated**: 2026-05-01 after course ingest

---

## 📋 Table of Contents

1. [Sourcing Rules](#1-sourcing-rules) — `sourcing.*`
2. [Pricing Rules](#2-pricing-rules) — `pricing.*`
3. [Upselling Rules](#3-upselling-rules) — `upsell.*`
4. [Stage Transition Rules](#4-stage-transition-rules) — `stage.*`
5. [CS Templates](#5-cs-templates) — `cs.*`
6. [Penalty Management](#6-penalty-management) — `penalty.*`
7. [Tag Triggers](#7-tag-triggers) — `tag.*`
8. [Tool Adoption Timing](#8-tool-adoption-timing) — `tools.*`
9. [Platform Entry Order](#9-platform-entry-order) — `platform.*`
10. [Photo Workflow](#10-photo-workflow) — `photo.*`
11. [Coordi Strategy](#11-coordi-strategy) — `coordi.*`
12. [Tax Strategy](#12-tax-strategy) — `tax.*`
13. [Revenue Tier Playbook](#13-revenue-tier-playbook) — `tier.*`
14. [Stock Rules](#14-stock-rules) — `stock.*`

---

## 1. Sourcing Rules

| Rule ID | Condition | Action | Source |
|---|---|---|---|
| `sourcing.exclude.brand` | `product.brand in [어그, 폴로, 라코스테, ...]` | `REJECT` | W1 |
| `sourcing.exclude.detailed` | `has(logo OR lettering OR printing)` | `REJECT` | W1 |
| `sourcing.exclude.sinsang_sale` | `sinsang.tag == 'SALE'` | `REJECT` (stock dump) | W1 |
| `sourcing.exclude.brand_ranked` | `ranked_due_to_brand_fame == True` | `REJECT` | W1 |
| `sourcing.include.plain_design` | `print_pattern == 'plain'` AND `market_validated == True` | `CANDIDATE` | W1 |
| `sourcing.cost_ratio` | `market_price >= 70,000` | `target_cost <= 30,000` | W1 |
| `sourcing.season_match` | `season(product) == current_season(+/- 1 month)` | `CANDIDATE` | W1 |
| `sourcing.color_request_minimum` | Color customization request | `require minimum_qty at 사입 stage` | W5 |
| `sourcing.ably.search_window` | Ably keyword search → analyze rank `100-300` (skip top 100) | `CANDIDATE` (white-space сонголт) | 2026-05-02 |
| `sourcing.ably.price_window` | Default URL filter `min_price=8000`, `max_price=108000` | server-side filter | 2026-05-02 |

> **`sourcing.ably.search_window` reasoning**: Эхний 100 нь хэт өрсөлдөөнтэй, шинээр ороход бидний эзлэх орон зай байхгүй. Rank 100-300 нь хангалттай эрэлттэй боловч **white-space-тэй** (top sellers ноёрхоогүй). Course-аас өвөрмөц derive хийсэн стратеги. Code-д: [src/knowledge/rules.py](../../src/knowledge/rules.py) `ABLY_SEARCH_WINDOW` + `RuleEngine.ably_search_window()` (`.env`-ээс override).

---

## 2. Pricing Rules

### Progression formula
| Rule ID | Condition | Price multiplier |
|---|---|---|
| `pricing.step.1_start` | New SKU, no sales yet | `cost × 2.0` |
| `pricing.step.2_daily_1+` | Daily sales ≥ 1 for 7 days | `cost × 2.2` |
| `pricing.step.3_ranked` | Entered platform ranking | `cost × 2.5` |
| `pricing.step.4_stable` | Stable in rank 200-500 | `cost × 2.7` |
| `pricing.step.5_top100` | Stable in top 100 | `cost × 3.0` |
| `pricing.step.6_hero` | Hero product, perfect metrics | `cost × 4.0` |

### Boundary rules
| Rule ID | Condition | Action |
|---|---|---|
| `pricing.min_low_cost` | `cost ≤ 10,000원` | `selling_price >= 24,800원` (역마진 방지) |
| `pricing.target.low_cost` | `cost ~ 10,000원대` | Final target ~ `39,800원` |
| `pricing.target.mid_cost` | `cost ~ 20,000원대` | Final target ~ `59,800원` |
| `pricing.market_deviation` | `price > market_avg × 1.5` | **WARN** (판매 저하 위험) |
| `pricing.stuck_at_2x` | `price == cost × 2` AND `daily_sales == 0` | **TRIGGER upselling** |

### Ranking + price relationship
| Rule ID | Condition | Action |
|---|---|---|
| `pricing.raise_on_spike` | `7d_sales_avg >= 5/day` | Suggest step+1 upgrade |
| `pricing.hold_on_slow` | `7d_sales_avg < 1/day` | No change, diagnose thumbnail |

---

## 3. Upselling Rules

| Rule ID | Condition | Action | Price delta |
|---|---|---|---|
| `upsell.long_sleeve` | 반팔/긴팔 원가 동일 | Add 긴팔 option | `+5,000원` |
| `upsell.inner_lining` | 겨울 아우터 AND 원가 ≥ 30,000원 | Add 밍크기모 option | `+10,000원` |
| `upsell.plus_one` | Top-ranked SKU + low-cost complement | 1+1 option | Customer basket uplift |
| `upsell.branding` | 판매 1개월+ 지속 | 택갈이 (tag replacement) | `cost + 2,300원` |

---

## 4. Stage Transition Rules

(Existing `04-INVENTORY-RISK-MODEL.md` + course enhancements)

| Rule ID | Condition | Transition |
|---|---|---|
| `stage.1_to_2.stock_from_sinsang` | `7d_sales >= 7` AND `stage == 1` | `STAGE 1 → STAGE 2` (stock 14 units) |
| `stage.2_to_3.source_from_china` | `rank <= 100` AND `30d_sales >= 100` AND `stage == 2` | `STAGE 2 → STAGE 3` (2-size compression) |
| `stage.downgrade` | `30d_sales < 30` AND `stage > 1` | `DOWNGRADE` one stage |
| `stage.3.size_compression` | Entering stage 3 | China L → KR S/M, China 2XL → KR L/XL |
| `stage.3.tag_removal` | At 사입 stage only | Remove China tags, unify |
| `stage.china.reserve` | Stage 3 | Min 2 weeks stock (5-7 day shipping) |

---

## 5. CS Templates

### Response matrix
| Rule ID | Incoming | Response (Korean) |
|---|---|---|
| `cs.template.delivery_known` | "언제 받을 수 있나요?" AND `eta_known == True` | "X요일 중으로 수령 가능하실 것 같습니다" |
| `cs.template.delivery_unknown` | "언제 받을 수 있나요?" AND `eta_known == False` | "다음 주 말 중으로 받으실 수 있습니다" |
| `cs.template.refund_request` | "반품/환불 요청" | "상품 회수 후 환불 승인 처리, 문 앞에 동봉해서 두면 수거 가능합니다" |
| `cs.template.refund_pending` | "환불금 왜 아직 안 들어왔어요?" | "카드사 최종 승인 후 환급 처리되므로 조금만 기다려주세요" |
| `cs.template.mid_cancel_late` | "주문 취소" AND `hours_since_order > 1` | "이미 발주 시작, 포장 완료되어 취소가 어렵습니다. 취소 원하시면 취소비 8,000원 계좌송금 부탁드립니다" |
| `cs.template.mid_cancel_early` | "주문 취소" AND `hours_since_order <= 1` | **NO fee, accept cancel** (not "동명이인 실수" template) |

### Workflow rules
| Rule ID | Rule |
|---|---|
| `cs.workflow.response_sla` | 24 hour in-app + 당일 platform 셀러톡 |
| `cs.workflow.batch_process` | Answer first, batch 환불/취소 once daily |
| `cs.workflow.no_top_page_notice` | 배송 지연 공지 **NO** on product top (이탈률 ↑) |

---

## 6. Penalty Management

| Rule ID | Condition | Action |
|---|---|---|
| `penalty.ship_delay.check` | `order_age_business_days > 2.5` AND `not_shipped` | **WARN** (before day 3) |
| `penalty.ship_delay.act` | `order_age_business_days >= 3` | Execute: 대체상품 search OR 가송장 OR personal contact |
| `penalty.cs_delay.platform_talk` | `셀러톡.incoming AND age > 6h` | **URGENT** — same day required |
| `penalty.cs_delay.in_app` | `app_inquiry AND age > 20h` | **WARN** — 24h approaching |
| `penalty.fake_tracking.risk` | `fake_tracking_count > 3 in 30d` | **HIGH RISK** — manually review SKU |

---

## 7. Tag Triggers

| Rule ID | Tag | Add condition | Remove condition |
|---|---|---|---|
| `tag.same_day_ship` | `[당일출고]` | `daily_sales >= 2` AND `stock_days >= 2` | Stock drops below 2 days |
| `tag.order_flood` | `[주문폭주]` | `reviews >= 5` | Never remove |
| `tag.self_made` | `[자체제작]` | `continuous_sales >= 30d` AND `택갈이_done == True` | Never remove |

---

## 8. Tool Adoption Timing

| Rule ID | Trigger | Action | Cost |
|---|---|---|---|
| `tools.3pl.start` | `daily_orders >= 1` | Sign up 3PL | Variable |
| `tools.ezadmin.start` | `daily_orders in [40, 50]` | Subscribe 이지어드민 | 월 300,000원 (첫 달 무료) |
| `tools.carrier.direct` | `daily_orders in [30, 40]` | Direct 택배사 contract | Discount over 3PL |
| `tools.saip_uncle.monthly` | vendor_count ↑ AND volume ↑ | Switch to 월 500,000원 | Fixed |

---

## 9. Platform Entry Order

### Men's clothing
```
Step 1: 하이버 (Hiver) ← 진입
Step 2: 4910              ← 실적 확보 후
Step 3: 룩핀 (Lookpin)     ← 실적 확보 후
```

### Women's clothing
```
Step 1: 에이블리 셀러스 (NOT 파트너스!) ← 진입
Step 2: 브랜디 (Brandi)                ← 실적 확보 후
Step 3: 지그재그 (Zigzag)              ← 실적 확보 후
```

### Entry criteria
| Rule ID | Platform | Criteria |
|---|---|---|
| `platform.entry.4910` | 4910 | 20+ products registered + 3+ selling |
| `platform.entry.lookpin` | 룩핀 | 20+ products + 3+ selling |
| `platform.entry.ably_sellers` | 에이블리 | Register as "셀러스" **not 파트너스** |

### SEO / search mode
| Rule ID | Platform | Mode |
|---|---|---|
| `platform.seo.lookpin` | 룩핀 | **SEO applied** (like Naver) — use "뭉텅이" keywords |
| `platform.seo.others` | 하이버, 에이블리, 4910 | AI-based exposure — free-form names |

---

## 10. Photo Workflow

### Required thumbnails per SKU
| Rule ID | Content | Count |
|---|---|---|
| `photo.thumb.main_forward` | 정방향 (front view) | 8-9 |
| `photo.thumb.coordi_cut` | 코디컷 (outfit) | 2-3 |
| `photo.thumb.total` | Total minimum | **11** |

### Color correction preset
```
드라마틱:   +25
휘도:       -15
선명도:     +5
명료도:     +20
대비:       +1
블랙포인트: +1
```

**Rule**: `photo.sharpness.max` = don't exceed "+5" on 선명도 (옷감 자글자글 방지)

### Tool stack
| Purpose | Tool | Cost |
|---|---|---|
| 체형/피부 보정 | SODA | Free |
| GIF optimization | EZGIF | Free |
| 사이즈표/상세페이지 | 미리캔버스 | Free |
| 누끼 (background removal) | remove.bg | Freemium |
| 촬영용 옷 조달 | 쿠팡 (주문 후 반품) | Zero-cost |

### GIF settings
| Type | Setting |
|---|---|
| Photo GIF | Optimize 40 |
| Video GIF | Optimize 41 |

---

## 11. Coordi Strategy

| Rule ID | Condition | Action |
|---|---|---|
| `coordi.reuse.background_only` | `rank > 100` | **SAME coordi, different backgrounds only** (pose NO change) |
| `coordi.switch_on_rank` | `rank <= 100` | New coordi: 해당 상품 + 신상품 매칭 |
| `coordi.new_product.weekly` | 매주 | Minimum 2 신상품 upload |
| `coordi.ably.daily_min` | Ably | ≥1 coordi/day, but vary backgrounds (duplicate detect 회피) |
| `coordi.4910.unlimited` | 4910 | 매일 가능 (hard limit 없음) |
| `coordi.dress.bg_only` | Dress products (원피스) | Mix impossible → background variation only |

---

## 12. Tax Strategy

| Rule ID | Condition | Rule |
|---|---|---|
| `tax.type.simple.saip` | 간이과세자 | 사입삼촌 대납 (현금) → 부가세 10% 생략 |
| `tax.type.general.vat` | 일반과세자 | VAT 포함가 결제 (매입 증빙) |
| `tax.employee.simple` | 간이과세자 + 직원 필요 | 프리랜서 등록 (건보료 절감) |
| `tax.employee.general` | 일반과세자 + 직원 필요 | 정직원 (비용 처리 가능) |
| `tax.youth_exempt` | 비수도권 AND age ≤ 34 | 종소세 5년 100% 면제 |
| `tax.youth_exempt.no_corp` | `tax.youth_exempt == True` | **법인 전환 금지** (혜택 상실) |
| `tax.delegate` | Any | 세무사 기장 위탁 (가산세 위험 회피) |

---

## 13. Revenue Tier Playbook

| Rule ID | Tier | Monthly Revenue | Strategy |
|---|---|---|---|
| `tier.t1.foundation` | Tier 1 | < 5M ₩ | **직접 실무** (no leverage) |
| `tier.t2.leverage_start` | Tier 2 | 5M - 10M | Part-time hiring for uploads + CS |
| `tier.t3.growth` | Tier 3 | 10M - 30M | Upload + CS fully delegated |
| `tier.t4.optimize` | Tier 4 | 30M - 100M | 거래처 원가 협상 + 순수익 극대화 |
| `tier.t5.scale` | Tier 5 | 100M+ | 기존 랭커 활용 신상품 추가 |
| `tier.anti.early_leverage` | Condition | `revenue < 5M AND leveraging == True` | **WARN** — inefficient |
| `tier.anti.complacency` | Condition | `revenue > 100M AND new_products_30d == 0` | **WARN** — stagnation risk |

---

## 14. Stock Rules

| Rule ID | Rule | Value |
|---|---|---|
| `stock.default_quantity` | Listing default stock | **100,000** (NOT 1,000) |
| `stock.reason.default` | Why 10만개 | Auto-soldout 방지 (ranking 손실 회피) |
| `stock.stage2.reserve` | Stage 2 | 1 week worth |
| `stock.stage3.reserve` | Stage 3 | 2 weeks worth (China shipping lag) |
| `stock.same_day.reserve` | `[당일출고]` tagged | Min 2 days worth |

---

## 🔌 Agent consumption patterns

### TrendHunter integration
```python
# Pseudocode
from docs.business_knowledge.rules import load_rules

rules = load_rules(category="sourcing")
for candidate in ably_trending:
    if rules.evaluate("sourcing.exclude.brand", candidate):
        reject(candidate, reason="brand")
        continue
    if rules.evaluate("sourcing.exclude.detailed", candidate):
        reject(candidate, reason="detail_heavy")
        continue
    # ...
```

### RankingMonitor integration
```python
rules = load_rules(category="pricing")
for sku in my_skus:
    velocity = sku.sales_velocity(days=7)
    current_multiplier = sku.selling_price / sku.cost
    next_step = rules.next_pricing_step(current_multiplier, velocity)
    if next_step > current_multiplier:
        alert(sku, f"Pricing lift opportunity: {current_multiplier:.1f}x → {next_step:.1f}x")
```

### CSResponder integration
```python
rules = load_rules(category="cs")
for inquiry in platform_inbox:
    template = rules.match_template(inquiry.text, inquiry.metadata)
    if template:
        draft_reply(inquiry, template.response)
        queue_human_review(inquiry, draft_reply)
```

---

## 📝 Maintenance protocol

1. Шинэ course batch ингест хийсэн тохиолдолд → энэ doc-д rule нэмнэ
2. Rule conflict үүсвэл → course timestamp-аар verify
3. DB schema тэлбэл → rules-ийг **DB table**-д хадгалах (v2 migration)
4. Rule тест: `tests/test_business_rules.py` (to be built)

---

## 🔗 References
- Course source videos: `docs/course-transcripts/*.md`
- FAISS semantic search: `.\venv\Scripts\python.exe -m scripts.ingest_video.search "query"`
- Synthesis analysis: `10-COURSE-SYNTHESIS.md`
- Original agent catalog: `08-AI-AUTOMATION-OPPORTUNITIES.md`
