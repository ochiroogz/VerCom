# 07 — Revenue Tier Strategy (사업 단계별 시행착오)

> Сар тутмын борлуулалтын тус бүрд шинэ тактик хэрэгтэй. AI ч мөн адил.

---

## 🟢 Stage 1: 5M ₩/сар (Эхлэгч)

### Гол сэтгэлгээ
> "Бүгдийг өөрөө хий. Leverage 0. Trial-and-error 100."

### Үйл ажиллагаа
- 직접 sourcing (Sinsang ranking-ийг өдөр бүр шалгах)
- 직접 listing (Smart Store-руу 1-2 SKU/day)
- 직접 packing
- 직접 CS

### **AI үүрэг энэ үед**: Минимум
- Trend detection дээр зөвхөн зөвлөгөө
- Бусад нь хүн өөрөө learning хийх ёстой

### Хийх ёсгүй зүйл
- Хүн хөлслөх
- 자동화 tool-д их хэмжээний мөнгө зарцуулах
- 3억/사 мөрөөдөх (overshooting)

---

## 🟡 Stage 2: 10M ₩/сар (Эффект бараа гарсан)

### Гол сэтгэлгээ
> "Хүн хөлслөх → CS + product upload."

### Үйл ажиллагаа
- "효자 상품" (hero product) олдсон → үүн дээр based, vsim 3 SKU нэмэх
- CS-ийг 1 хүнд delegate хийх
- Product upload-ыг 1 хүнд delegate хийх

### **AI үүрэг**:
- ⭐ **Hero product analysis** — яагаад тэр SKU spike авав?
- ⭐ Hero-ийн pattern давтан 3 шинэ SKU зөвлөх
- CS template generation

---

## 🟠 Stage 3: 30M ₩/сар (Маржин focus)

### Гол сэтгэлгээ
> "Pure profit-ийг up хийх 'proposal'."
> Эх үүсвэрийн өртөг ↓ + AOV (객단가) ↑.

### Үйл ажиллагаа
- Хятад арилжаа эхлэх
- Bundle deal (top + bottom set) хийх
- Premium accessory upsell

### **AI үүрэг**:
- ⭐⭐ **Хятад visual matching** (Sinsang → 1688)
- ⭐⭐ **Dynamic pricing** suggestion
- ⭐⭐ **Bundle recommendation** engine

---

## 🔴 Stage 4: 100M ₩/сар (Гүйж дуудах үе)

### Гол сэтгэлгээ
> "Top 10 ranking-д бараагаа full-spread!"
> "Wave дээр сэлүүрд!"

### Үйл ажиллагаа
- Бараа upload-ийг tripled
- 코디 + 기획전-ийг бүх боломжтой channel-д
- Бренд identity хөгжүүлж эхлэх

### **AI үүрэг**:
- ⭐⭐⭐ **Daily ranking position monitoring** (every SKU)
- ⭐⭐⭐ **기획전 deadline alerts**
- ⭐⭐⭐ **Coordi auto-generation pipeline**
- ⭐⭐⭐ **CS auto-responder** for repeat questions

---

## 🟣 Stage 5: 300M ₩/сар (Бренд + бие даасан mall)

### Гол сэтгэлгээ
> "99% delegation. Time abundance."
> "Барааны vertical commerce-аас гадуур шинэ pipeline үүсгэх."

### Үйл ажиллагаа
- Бие даасан mall (Shopify/Cafe24)
- Influencer marketing
- Brand storytelling

### **AI үүрэг**:
- ⭐⭐⭐⭐ **Brand strategy AI consultant**
- ⭐⭐⭐⭐ **Visual brand asset generation**
- ⭐⭐⭐⭐ **Influencer matching algorithm**

---

## 🚦 VerCom AI MVP-ийн зорилт

### MVP scope (Stage 1 → 2 boundary)
**Зорилго**: Хэрэглэгчийг 1-3 сард 5M ₩ → 10M ₩ хүртэл хүргэх.

### Гол агентууд
| Agent | Stage 1 | Stage 2 | Stage 3+ |
|---|---|---|---|
| **TrendHunter** | ✅ Гол value | ✅ | ✅ |
| **SourcingPro** (visual match) | 🟡 (manual confirm) | ✅ | ✅ |
| **CopywriterAI** | ✅ Гол value | ✅ | ✅ |
| **CoordiArtist** | ❌ (Stage 1-д хэт эрт) | ✅ | ⭐⭐⭐ |
| **StageTransitionDecider** | ❌ | ✅ Гол value | ⭐⭐⭐ |
| **CSAutoResponder** | ❌ | 🟡 template only | ✅ |
| **PricingOptimizer** | ❌ | 🟡 zəv lаагтай | ✅ |
| **RankingMonitor** | 🟡 | ✅ | ⭐⭐⭐⭐⭐ |
| **PlanningEventTracker** | ❌ | 🟡 | ⭐⭐⭐⭐ |

### Эхний release-д заавал байх ёстой
1. ✅ TrendHunter (Ably + 4910 + Hiver Best 100)
2. ✅ SourcingPro (Sinsang visual match)
3. ✅ CopywriterAI (Korean, platform-specific)
4. ✅ RankingMonitor (daily snapshot, time-series DB)
5. ✅ StageTransitionDecider (rule + LLM judge)
