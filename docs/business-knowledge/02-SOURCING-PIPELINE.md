# 02 — Sourcing Pipeline: 신상마켓 + Хятад + 사입삼촌

## 🏬 신상마켓 (Sinsang Market) — Гол sourcing platform

### Юу вэ?
Дондэмүний бөөний барааг **онлайнаар захиалах** гэсэн B2B mobile/web app. Тао바오 шиг боловч **Корей шуудтай**.

### Бүртгэл хийх шаардлага
- **사업자등록증** (Business Registration Certificate) → Заавал
- **Smart Store URL** → ажил хийж байгаагаа баталгаажуулахад

### Sourcing-ийн 2 арга

#### Арга 1: 신상마켓 дотоод ranking
- Mobile app дотор `랭킹` taб
- Тэр rank нь зөвхөн **셀러 (seller)** -ын сонирхол + захиалгын хэмжээ
- Тиймээс end-customer ranking биш — энэ нь **buyer signal**, leading indicator
- Гэхдээ blindly эс ашиглаж, дараах шүүлтүүртэй:
  1. Зах зээлийн үнийн судалгаа → миний sourcing хязгаарт орох эсэх
  2. **무지 (no-print) дизайн уу?** → over-print/up-sell хийх боломж

#### Арга 2: 어그시장 (Eosa Market) — Vertical Korean wholesale market
- Илүү тусгай, премиум category
- Хувийн мэдээллээр оруулах боломжгүй (нийтийн сурталчилгаа байхгүй)
- Зөвхөн EzAdmin тушаасан seller-уудад нээлттэй

### 거래처 (vendor) зөвлөгөө
> "Top ranking бараатай vendor-уудыг сайн судал. Сайн vendor нь 2-3 сар тутамд гарч ирдэг."

→ **Honey vendor (꿀통 거래처)** жагсаалтыг үргэлж өргөтгөнө.

---

## 🏭 Хятад арилжаа — Зөвхөн Stage 3-д

### Хэзээ?
Бараа 1-2 долоо хоног тогтмол борлогдсоны дараа л.

### Эх сурвалжууд
- **1688.com** — B2B platform
- **Тао바오** — B2C, гэхдээ ихэвчлэн background image-аар ашигладаг

### Гүйлгээ хийх арга
- 직접 (Шууд) — Хятад дотор itoshop, 구매대행 (purchasing agent)
- ЭСВЭЛ Korean buy-and-ship companies
- 7-15 хоногийн lead time → **тиймээс зөвхөн proven SKU дээр хийнэ**

### Хямдралын маржин
| Эх сурвалж | Дундаж нэгжийн өртөг | 마진 |
|---|---|---|
| Sinsang | 8,000 - 12,000 ₩ | 30-40% |
| Хятад (1688) | 3,000 - 6,000 ₩ | 50-70% |

---

## 🚚 사입삼촌 (Saip-Uncle / Дондэмүн pickup helper)

### Юу вэ?
**Бие даасан хүн (контрактор)** — Дондэмүний бөөнчдөөс өдөр бүр (7-9 өглөө) бараа авч ирээд таны байр / оффис / 3PL руу хүргэдэг.

### Яаж олох вэ?
1. [sellerocean.com](https://sellerocean.com) → "사입삼촌 구인" хэсгээс хэн нэгнийг сонгох
2. Эсвэл байгаа хувцасны 거래처 (vendor)-аас "тэр хавьд ажилладаг сайн uncle танихгүй юу" гэж асуух

### Гүйлгээ
**Эхэндээ**:
- 건별 (per-pickup) — vendor нэг бүрээр төлбөр
- 대납 (substitute payment) — таны өмнөөс vendor-д бэлэн мөнгө төлдөг → vendor 11,000 → uncle 10,000 → vendor 10,000

**Хэмжээ томрох тусам**:
- 월대 (monthly retainer) — сар бүрийн тогтмол төлбөр

### Гүйлгээний flow

```
Та (Smart Store) → захиалга авдаг
    ↓
Та → 사입삼촌-руу KakaoTalk:
    "Өнөөдөр A vendor, B vendor, C vendor-аас сайп!
     Барааны нэр + хэмжээ + тоо хэмжээ"
    ↓
Маргааш өглөө: бараа таны байранд байгаа
    ↓
Та → Сав, ачих → Гүйлгээ хийх
```

### ⚠️ Critical insight
> **사입삼촌-ийг автоматжуулах БОЛОМЖГҮЙ**. Тэр бол physical human node юм.
> Бид зөвхөн "Order summary → KakaoTalk message" дамжуулах AI-тай байж болно.

---

## 🎁 Бэлэн savлалт

- **팩토리닷컴** (packtori.com) — таксти sav-ийг тогтмол байдаг
- HD택배봉투 40x50 (зун) / 55x65 (өвөл)

---

## 🔍 AI боломж энэ stage-д

| Үйл ажиллагаа | AI-ын үүрэг | Tool |
|---|---|---|
| 신상마켓 ranking бараа scraping | ✅ Шаардлагатай | Playwright + headless browser |
| Vendor reputation scoring | ✅ AI score | LLM analysis on vendor history |
| Visual matching (Ably trend → Sinsang product) | ✅✅✅ Гол value | Gemini Vision / GPT-4V |
| 사입삼촌 messaging | ⚠️ Зөвхөн template + summary | KakaoTalk integration |
| Хятад арилжаа decision | ✅ Орлого/нөөцийн thresholds дээр trigger | Rule engine + AI confirmation |
