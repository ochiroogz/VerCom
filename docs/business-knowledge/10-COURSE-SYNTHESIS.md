# 10 — Course Synthesis (5 видеоны нэгтгэл)

> **Эх сурвалж**: 버월프 비공개 курсын 5 цуврал видео (~12 цаг контент)
> **Ингест огноо**: 2026-05-01 (overnight batch via RAG pipeline)
> **Давхардсан агуулгыг**: `00`—`09` docs-тай cross-reference хийсэн
> **Зорилго**: Өмнөх Notion-based судалгаанаас **илүү нарийвчлалтай actionable rules**, 
> дутуу орхигдсон хэсгүүдийг нөхөх (tax, penalty, CS templates, photo workflow, tag triggers)

---

## 🗺 Course Map

| # | Видео | Хичээл | Chunks | Summary |
|---|-------|--------|--------|---------|
| 1 | 6-HgES-4MJw | 1주차: Foundation + CS + Pricing | 60 | Бизнесийн мөн чанар, анхны CS/үнийн суурь |
| 2 | xEvKJ5YWNRo | 2주차: 이지어드민 + Photo workflow | 150 | Tool setup + бүтээгдэхүүний зургийн дундаж |
| 3 | 6lNLvhy8H4k | 3주차: Platform upload + Exposure | 32 | Платформ тус бүрийн listing logic, 코디 |
| 4 | 7i0baUEWFhg | 4주차: Penalty + Size + Tax + Scaling | 8 | Penalty management, tax strategy, revenue tiers |
| 5 | KyMakuR0bp4 | 4주차 Q&A | 3 | Тодорхойлолт, жижиг нэмэлтүүд |

**FAISS index**: `docs\course-transcripts\_index\` — 256 chunks across 5 videos
**Хайлт**: `.\venv\Scripts\python.exe -m scripts.ingest_video.search "query"`

---

## 🆕 Course-ээс гарсан ШИНЭ мэдээлэл (Notion-д байгаагүй)

### 1. CS Template system — 96% асуултыг 5 template-ээр хариулна

Week 1 [44:01] timestamp. Энэ нь бүрэн **шинэ системч** мэдээлэл.

| Нөхцөл | Template (Korean) |
|---|---|
| 배송 문의 (огноо тодорхой) | "○요일 중으로 수령 가능" |
| 배송 문의 (огноо тодорхойгүй) | "다음 주 말 중으로" |
| 환불 처리 | "상품 회수 후 환불 승인 처리, 문 앞에 동봉해서 두면 수거" |
| 환불금 미입금 | "카드사 최종 승인 후 환급 처리" |
| 중도 취소 (발주 후) | "이미 발주 시작, 포장 완료. 취소 원하면 취소비 8,000원 계좌송금" |

**Exception**: Захиалгаас 1 цагийн дотор цуцлалт → **취소비 청구ЭС хий** (клейм эрсдэл), "동명이인 실수"-тэй холбож тайлбарлана.

**CS workflow rule**: 문의 답변 дууссаны дараа → 메모장에 жагсааж, 환불/취소 창аас **일괄 처리** хийнэ.

### 2. Pricing progression formula (анх удаа цогц хэлбэрээр)

Week 1 [55:02] + Week 3 [02:27:00]

```
Step 1: 원가 × 2.0    ← Эхлэлт (sales skill муу үед)
Step 2: 원가 × 2.2    ← Өдөр 1+ борлогдсон үед
Step 3: 원가 × 2.5    ← Ranking-д орсон үед
Step 4: 원가 × 2.7
Step 5: 원가 × 3.0    ← Stable top 100
Step 6: 원가 × 4.0    ← "Hero" product, business index perfect
```

**Nominal target**:
- 원가 10,000원대 → 최종 39,800원
- 원가 20,000원대 → 최종 59,800원

**Rule**: 2배로 계속 팔린다면 → 판매 방식 잘못, **업셀링 강제 필수**.

**최소가 규칙 (Week 3)**: 원가 10,000원 이하 → **24,800원 이상** (역마진 방지).

### 3. Upselling concrete techniques

| 기법 | 조건 | 가격 변화 |
|---|---|---|
| 긴팔 버전 | 반팔/긴팔 원가 동일 | +5,000원 |
| 안감 추가 | 겨울 아우터 원가 3만원+ | +10,000원 (밍크기모) |
| 1+1 옵션 | 상위 노출 상품 + 저가 바라일 | 객단가 상승 |
| 택갈이 (자체제작) | 판매 1개월+ 지속 | +2,300원 / 브랜딩 |

### 4. Sourcing exclusion + inclusion rules

**DO NOT source**:
- 브랜드 상품 (어그, 폴로, 라코스테 г.м.)
- 명확한 디테일 (로고, 레터링, 프린팅)
- 신상마켓 "세일" 태그 (재고떨이)
- 브랜드 인지도로 ranked 상품

**DO source**:
- 무지 디자인 (no-print)
- 시장 검증된 (ranking-д орсон) SKU
- 시즌 적합 (weather + calendar match)
- 원가 기준: 시장가 7-8만원 → 원가 30,000원 이하

### 5. Product index insight (2주차 보강 + Q&A)

Product index (상품 지수) нь:
- 취소율, 반품률, 클릭률, 구매 전환율 →  CTR 등 복합 계산
- **Volume > margin**: 2만원 × 5 = 5만원 × 2 (ижил 상품지수)
- Thumbnail + 코디컷 нь **#1 фактор** (Week 5 [10:30])

### 6. Platform entry order (анх удаа тодорхой)

**Эрэгтэй**:
```
하이버 (Hiver) → 4910 → 룩핀 (Lookpin)
                    ↑ 실적 확보 후
```

**Эмэгтэй**:
```
에이블리 셀러스 (Ably Sellers) → 브랜디 → 지그재그
                             ↑ 실적 확보 후
```

> ⚠️ **КРИТИК засвар**: Эмэгтэй хувцас нь **"Ably 파트너스" биш "Ably 셀러스"** руу орох ёстой. 
> `03-PLATFORM-MATRIX.md`-д энэ ялгааг шинэчлэх хэрэгтэй.

**Entry 기준 (4910/룩핀)**:
- 상품 20개 이상 등록
- 꾸준히 판매되는 상품 3개 이상

### 7. Tool adoption timing rules

| Tool | Trigger | Cost |
|---|---|---|
| 3PL | 하루 주문 **1개 이상** 발생 | variable |
| 이지어드민 (EzAdmin) | 하루 주문 **40-50건 이상** | 월 300,000원 (첫 달 무료) |
| 택배사 직접계약 | 하루 주문 **30-40건 이상** | 3PL 탈피 |
| 사입삼촌 월급제 | 거래처 수 증가 | 월 500,000원 |

### 8. Photo workflow (완전 新)

**Thumbnails per SKU**: 정방향 8-9장 + 코디컷 2-3장 = **총 11장 이상**

**Color correction preset (Korean fashion optimization)**:
```
드라마틱: +25
휘도:    -15
선명도:  +5
명료도:  +20
대비:    +1
블랙포인트: +1
```

**Warning**: 선명도 너무 높이면 → 옷감 품질 저하 보임 (과도 적용 금지).

**Tools stack (모두 무료/저비용)**:
- **SODA** — 머리 크기, 발 사이즈, 체형 보정
- **EZGIF** — 사진 GIF Optimize 40, 영상 GIF Optimize 41
- **미리캔버스** — 사이즈표, 상세페이지, 썸네일 조정
- **remove.bg** — 누끼
- **쿠팡 반품** — 촬영용 옷 비용 절감 꿀팁 ([02:39:07])

### 9. Tag triggers (자동화 가능)

| Tag | 조건 | 액션 |
|---|---|---|
| `[당일출고]` | 하루 판매량 2-3+ (꾸준히) + 2일치 재고 | 상품명에 추가 |
| `[주문폭주]` | 리뷰 건수 ≥ 5개 | 상품명에 추가 |
| `[자체제작]` | 판매 1개월+ 지속 + 택갈이 완료 | 상품명 + 브랜딩 |

### 10. 재고 수량 기본값 규칙

**Stock quantity default = 100,000 (NOT 1,000)**.

이유: 누적 판매 후 자동 품절 처리되어 랭킹 손실 방지.

### 11. 직진배송/하루배송 (Brandi/Zigzag 핵심)

- **쿠팡 로켓배송과 유사** 기능
- **전환 트리거**: 자연 판매 3-5개/일 발생 → 입고
- **효과**: 판매량 급증

### 12. Penalty management (Week 4, 완전 新)

**2가지 페널티 유형**:

| 페널티 | 기준 | 대응 |
|---|---|---|
| 배송지연 | 영업일 3일 초과 | 대체상품 or 가송장 + 개인 연락 |
| CS 처리 지연 | 24시간 내 답변 누락 | 셀러톡 수신 → 당일 내 회신 |

**중요 원칙**:
- 배송 지연을 **상세페이지 상단에 공지하지 마라** → 이탈률 ↑, 상품 점수 ↓
- 개인 연락(KakaoTalk)이 플랫폼 셀러톡보다 안전
- 매일 1회 취소/환불 일괄 처리 (워크플로우 최적화)

### 13. Size unification strategy (2-size trick 보강)

`04-INVENTORY-RISK-MODEL.md`-д "2-size trick" байгаа, харин Week 4-д **concrete mapping** өгсөн:

```
중국 사이즈 L     → 한국 S / M (unified, tag removed)
중국 사이즈 2XL   → 한국 L / XL (unified, tag removed)
상세페이지 표기: S/M 간 1cm 차이, L/XL 간 1cm 차이 (사이즈표 정렬)
```

**중국 재고**: 최소 2주치 (배송 5-7일 소요)

### 14. Tax strategy (완전 新)

**간이과세자 (~0.3% VAT)**:
- **사입삼촌 대납 결제** (현금) 활용 → 부가세 10% 추가 부담 불필요
- 직원 채용 → **프리랜서 등록** (건보료 절감)

**일반과세자**:
- VAT 포함가 결제 (매입 증빙 필수)
- 직원 채용 → **정직원** (비용 처리)

**청년창업 세액감면** (비수도권 + 만 34세 미만):
- 종소세 **5년 100% 면제**
- **법인 전환 금지** (혜택 상실)

**세무사 기장 위탁 권장** (세금 신고 직접 처리 금지 → 가산세 위험).

### 15. Revenue tier scaling (완전 新)

| 구간 | 전략 | 행동 |
|---|---|---|
| 월 500만원 이하 | **직접 실무** | 레버리지 금지, 시스템 파악 |
| 월 1천~3천만원 | **파트타임 위임** | 상품 등록 + CS 위임 |
| 월 3천만원+ | **원가 절감 협상** | 거래처 제안, 순수익 극대화 |
| 월 1억+ | **확장** | 기존 랭킹 활용 신상품 추가 |

**핵심**: 500만원 구간에서 레버리지 시도 금지 → 시스템 미파악 상태에서 비효율.

---

## ⚠️ Existing docs дотор шинэчлэх ёстой зүйлс

### Засвар A: `03-PLATFORM-MATRIX.md`
- ❌ "Ably 파트너스" → ✅ "Ably 셀러스" (эмэгтэй хувцас)
- Course Week 2 [confirmation]

### Засвар B: Coordi strategy (`05-TOP-EXPOSURE-PLAYBOOK.md`)
- Existing: "Background, pose-ийг бага зэрэг өөрчлөн" (vague)
- Course (Week 3): **"Same coordi, different backgrounds ONLY"** — traffic concentration. **어ch**: 배경 변경만 (pose 변경 NO).
- **Reason**: 매주 다른 코디 → traffic 분산 → 상품 지수 정체 (70-80% 초보자 실수)

### Засвар C: Stock quantity default
- Existing docs: unspecified
- Course Week 3: **10만개 설정** 강제 규칙 추가 (not 1,000)

### Засвар D: Pricing strategy (`01-BUSINESS-MODEL.md`)
- Existing: "25-35% margin" generic
- Course: 구체적 6-step progression (위 §2 참조)

### Засвар E: Coordi-ийн weekly cadence (`05-TOP-EXPOSURE-PLAYBOOK.md`)
- Existing doc: 화요일 코디 1 (4910)
- Course: **4910은 매일 가능** (unlimited) — doc 쿼리 표 업데이트

---

## 🎯 Course-аас урган гарах шинэ MVP агентууд

Эдгээр нь одоогийн 2 агенттай (TrendHunter, RankingMonitor) эн зэрэгцэн ажиллана:

### A. **CSTemplateResponder** (P1)
- **Input**: Platform CS inbox (시스템 문의)
- **Logic**: 문의 → 5 template 중 가장 비슷한 것 선택
- **Output**: Draft 답변 (human approve before send)
- **RAG context**: Course CS templates (위 §1)

### B. **PriceProgressionAdvisor** (P1)  
- **Input**: SKU sales velocity + current price
- **Logic**: 2x → 2.2x → 2.5x → 2.7x → 3x → 4x rules
- **Output**: "Price lift suggestion" notification
- **RAG context**: Course pricing formula (위 §2)

### C. **TagAutoManager** (P2)
- **Input**: Daily ranking snapshot + reviews + stock level
- **Logic**: Tag trigger matrix (위 §9)
- **Output**: 상품명 update через API/Playwright
- **Side**: TagHistory table

### D. **PenaltyGuard** (P1)
- **Input**: Order list (pending shipments + CS inbox)
- **Logic**: 
  - Order → 영업일 3일 임박 → 경고
  - CS → 24시간 임박 → 경고
- **Output**: Email + Notion alert
- **RAG context**: Course penalty rules (위 §12)

### E. **SourcingFilter** (P1) — дараах trend detection-ийн дараа үргэлж ажиллуулна
- **Input**: Trending SKU candidate
- **Logic**: Brand exclusion + detail exclusion + 세일 exclusion
- **Output**: PASS / REJECT with reason
- **RAG context**: Course sourcing rules (위 §4)

---

## 📊 Implementation Priority

### 즉시 구현 (MVP 확장 — Sprint 1)
1. **SourcingFilter** — TrendHunter-ийн output-т тусгайлсан filter layer
2. **PenaltyGuard** — Ордер staлал-аас эрсдэлийг урьдчилан хэлнэ
3. **PriceProgressionAdvisor** — RankingMonitor-д integrated зөвлөмж

### Дараагийн Sprint
4. **CSTemplateResponder** — Human-in-the-loop CS workflow
5. **TagAutoManager** — Product listing synchronization

### Optional / Post-MVP
6. **PhotoQualityChecker** — Уол 11 зураг стандартыг шалгах
7. **TaxStrategyAdvisor** — Revenue tier-д тохирох tax optimization зөвлөмж

---

## 🔗 Related docs
- `00-OVERVIEW.md` — Бизнесийн мөн чанар
- `08-AI-AUTOMATION-OPPORTUNITIES.md` — Original agent catalog (энэ doc-ийн дагуу өргөтгөх)
- `11-BUSINESS-RULES-DB.md` — Structured JSON/YAML rules (RAG context)
- `course-transcripts/` — Бүтэн Markdown summaries
- `course-transcripts/_index/*.faiss` — Semantic search index
