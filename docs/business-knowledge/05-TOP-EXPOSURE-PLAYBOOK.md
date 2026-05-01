# 05 — Top Exposure (상위노출) Playbook

## 🎯 Гол зарчим

> **"Үнэгүй channel-ээс эхлэн, дараа нь л зар (광고) тавьдаг."**
>
> 광고 → SKU аль хэдийн "spike" авсан үед л 10,000-20,000 ₩-ын жижиг сум.

---

## 📅 Долоо хоногийн стандарт content cadence

### Эрэгтэй платформ (Hiver, Lookpin, 4910)
| Өдөр | Үйл ажиллагаа |
|---|---|
| Даваа | Top + Bottom + SET listing |
| Мягмар | 코디 1 (4910 — хязгааргүй) |
| Лхагва | Top + Bottom |
| Пүрэв | 코디 (Hiver/Lookpin — week limits) |
| Баасан | SET listing |

### Эмэгтэй платформ (Ably, Бранди, 지그재그)
| Өдөр | Үйл ажиллагаа |
|---|---|
| Өдөр бүр | 1-3 product upload |
| Өдөр бүр | 1-2 코디 (Ably — duplicate avoid) |
| Долоо хоногт 2-3 | Community engagement |
| Долоо хоногт 1 | 기획전 апплликэйшн |

---

## 🪜 5-Layer Top Exposure Pyramid

```
       ┌──────────────────────┐
   5   │  PAID ADS (10-20K ₩) │  ← Зөвхөн spike SKU
       └──────────────────────┘
       ┌──────────────────────────┐
   4   │  기획전 (MD planning)    │  ← Main banner orох
       └──────────────────────────┘
       ┌──────────────────────────────┐
   3   │  COMMUNITY (post + review)   │  ← Free traffic
       └──────────────────────────────┘
       ┌──────────────────────────────────┐
   2   │  코디 (Coordi/style posts)       │  ← Free, daily
       └──────────────────────────────────┘
       ┌──────────────────────────────────────┐
   1   │  PRODUCT LISTING (SEO + visual)      │  ← Foundation
       └──────────────────────────────────────┘
```

**Хэзээ дараагийн layer руу шилжих вэ?**
- Layer 1-2: Хийх ёстой (no-brainer)
- Layer 3: Эхний хагаст
- Layer 4: 1-р сартаас хойш ranking авч эхлэх үед
- Layer 5: Зөвхөн "tipping point" дээр

---

## 🎨 Coordi (코디) Best Practices

### Үндсэн дүрэм
1. **Real DOL outfit зураг** ашиглах (биш product-only catalog photo)
2. Олон бараа **тагласан** байх — top + bottom + accessory
3. **КРИТИК (Course Week 3-т баталсан)**: **SAME coordi, зөвхөн BACKGROUND өөрчилнө** (pose change NO)
   - Шалтгаан: traffic concentration — ижил coordi нь Korean алгоритмд "тогтвортой сигнал" илгээнэ
   - 초보자 70-80%-ийн алдаа: 매주 다른 코디 → traffic 분산 → 상품지수 정체
4. Үнэхээр өөрөө style хийсэн гэх дүртэй

### Coordi reuse strategy (Course §11)
| Нөхцөл | Үйлдэл |
|---|---|
| `rank > 100` | Same coordi, different backgrounds — weekly upload |
| `rank ≤ 100` | Switch to new coordi: 해당 상품 + 신상품 매칭 |
| 매주 | Minimum 2 신상품 upload |
| 원피스 상품 | Mix impossible → background variation only |

### Ably-д specific
- Coordi tag хийхээс өмнө бараагаа **♥ (찜)** тэмдэглэх ёстой (нийтлэг initial mistake)
- 1 долоо хоногт хамгийн багадаа **1 coordi заавал**

### 4910-д specific
- Хязгааргүй coordi → өдөр бүр upload хийх боломжтой
- Зөвхөн encryption нь 1 SKU-аас 5+ coordi-ийг олон углаасаар хийх

---

## 📊 기획전 (Planning Event) орох critical info

### Шалгуурууд
| Криттериа | Хэдэн ₩ |
|---|---|
| Main banner orox | < 5,000 ₩ seller burden |
| Sub banner | < 2,000 ₩ seller burden |
| Top exposure (top of MD) | Хувийн appeal MD-руу хийх |

### Process
1. Платформын "기획전 신청" tab дээр submit
2. MD-руу **тогтмол** имэйл/мессеж: "Гол banner-д тавиач"
3. Approve хийсний дараа event активт орох
4. Event дуустал хямдрал хийнэ

---

## 💬 Ably community engagement (особенно эмэгтэй side)

### Trick 1: Hot post-ыг үүсгэх
- 게시물 + 투표 + 사진 заавал
- Review point ашиглан "comment incentive" үүсгэх
- Comment-аар зөвлөмж бичиж product tag хийнэ

### Trick 2: Бусад post-ын comment-д "infiltrate"
- Эхлээд бусад брэндийг tag хийх (зориудаар үнэтэй брэнд)
- Дараа нь "yangis tail" — өөрийн хямд бараагаа tag
- "Real consumer review" feel татах

### ⚠️ Ethics зөв заагаа
> Энэ техникыг бид AI-ээр хийх ёстой юу? Сайн биш юм. Бид зөвхөн:
> - Authentic content үүсгэх template өгнө
> - Хүн өөрөө бичих ёстой
> - Кампаны буюу partnership-ийн legitimacy байх ёстой

---

## 🔍 AI боломж энэ stage-д

| Үйл ажиллагаа | AI value | Tool stack |
|---|---|---|
| Coordi-ийн caption + emoji generation | ⭐⭐⭐⭐⭐ | Claude Opus 4.7 (Korean) |
| Background image variation generation | ⭐⭐⭐⭐ | Stable Diffusion + ControlNet |
| 기획전 deadline tracking | ⭐⭐⭐⭐⭐ | Calendar + scraping |
| MD-ruu auto-message draft | ⭐⭐⭐ | LLM template |
| Community trend detection | ⭐⭐⭐⭐ | LLM analyze posts |
| **"When to switch to ad"** decision | ⭐⭐⭐⭐⭐ | Time series + threshold |
