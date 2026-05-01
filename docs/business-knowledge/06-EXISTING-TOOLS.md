# 06 — Existing Tools (Build vs Buy decision)

> **Critical insight**: Бид зөвхөн "AI value" нэмэхэд анхаарна. Бэлэн tool-уудыг **build хийхгүй**, integrate хийнэ.

---

## 🛒 EzAdmin (이지어드민) — Order Management Hub

### Юу вэ?
**Корейн нэгдсэн open-market захиалга удирдлагын платформ**. SmartStore + Coupang + Hiver + Ably + Lookpin + 11번가 + Brandi + Zigzag болон бусдын захиалгуудыг **нэг dashboard**-аас удирдана.

### Хийдэг зүйлс
1. **Захиалга цуглуулах** — Бүх платформоос дугаар нэгтгэнэ
2. **Бараа sync** — Smart Store-аас бусад руу listing шилжүүлэх
3. **Inventory tracking** — нөөц хэдэн ширхэг үлдэв
4. **Tracking number upload** — Гүйлгээ хийсэн дугаар ачаа эзэмшигч руу буцааж явуулах
5. **CS template** — Standardize-сэн хариу
6. **Settlement (정산)** — Орлого тооцох

### Үнэ
- Сар тутмын subscription (~50,000-150,000 ₩)
- Free tier хязгаартай

### ⚠️ Бидний хариу үйлдэл
> **Build хийхгүй** — EzAdmin аль хэдийнээ үүнийг шийдсэн.
>
> Бид зөвхөн:
> - EzAdmin → API эсвэл DB sync (хэрэв тэд API нээдэг бол)
> - Эсвэл EzAdmin export CSV-ыг auto-import хийнэ
> - Бидний AI зөвхөн **decision layer** өгнө (хэдийг дахин захиалах, ямар бараа discontinue хийх г.м.)

---

## 📦 Cafe24 MarketPlus (카페24 마켓플러스)

### Юу вэ?
**1 удаа Smart Store-д upload → 1 товчоор бусад платформ руу тарах** хэрэгсэл.

### Хийдэг зүйлс
1. Smart Store master listing → HTML тэмдэг үүсгэх
2. Hiver/Ably/Lookpin/4910/Brandi/Zigzag-ийн **тус бүрийн admin panel-руу автоматаар upload**
3. Image, description, price автоматаар translate хийнэ
4. Платформын талбар бүрд тохирсон format-аар бэлдэнэ

### Limitation
- Бараа нэр (상품명) **тус бүр гар утсаар тохируулах хэрэгтэй** (SEO дүрэм өөр өөр)
- Зарим нөхцөл байдалд "?-box" гарч ирдэг → гар утсаар delete хийдэг
- Daily limit байдаг (5-50 SKU/day depending on subscription)

### ⚠️ Бидний хариу үйлдэл
> **Build хийхгүй** — Cafe24 MarketPlus аль хэдийнээ "upload distribution" асуудлыг шийдсэн.
>
> Бид зөвхөн:
> - **Бараа нэрийг тус бүрийн платформын дүрмээр AI-ээр generate** хийдэг (Claude Opus)
> - **Detail page-ийн HTML-ийг AI-ээр generate** хийдэг (DALL-E + Claude)
> - **Upload trigger хийх** — MarketPlus interface-руу final push (Playwright UI automation)

---

## 🚚 3PL Services

### Сонголтууд
- **굿스플로** — Олон жижиг seller ашигладаг
- **CJ대한통운** — Том operations
- **택배 자체 (өөрөө сав хийх)** — Эхлэлийн үед

### ⚠️ AI хариу үйлдэл
> Зөвхөн **packaging label** generation, address parsing г.м. micro-task.

---

## 💬 Communication Tools

### KakaoTalk (카카오톡)
- 사입삼촌 болон vendor-ууд бүгд KakaoTalk
- Phone-аас group/individual messaging
- Bot API хязгаартай (зөвхөн business account)

### ⚠️ AI хариу үйлдэл
> **Captcha + 2FA + KakaoTalk bot API** complexity-аас болж бид зөвхөн:
> - "Order summary draft" → AI бэлддэг
> - Хэрэглэгч копи pasting хийдэг

---

## 🧠 Build vs Buy Decision Matrix

| Capability | Build? | Reason |
|---|---|---|
| Order management | ❌ Buy (EzAdmin) | Бэлэн, гүйцэт, хямд |
| Listing distribution | ❌ Buy (Cafe24 MarketPlus) | Бэлэн, найдвартай |
| 3PL fulfillment | ❌ Buy | Physical operation |
| KakaoTalk messaging | ❌ Manual | Bot API хязгаартай |
| **Trend detection** | ✅ Build | АI value, no existing tool |
| **Visual product matching** | ✅ Build | АI value, no existing tool |
| **Korean copywriting** | ✅ Build | АI value, manual labor-intensive |
| **Coordi caption + image** | ✅ Build | АI value |
| **Stage transition decisions** | ✅ Build | АI value, ML/rule engine |
| **Daily ranking snapshots** | ✅ Build | Data infrastructure |
| **CS auto-response** | ⚠️ Partial | EzAdmin template + AI tone |
| **Pricing optimization** | ✅ Build | АI value, dynamic |

---

## 🎯 Зөвхөн "AI value" нэмэх уг бүтээгдэхүүн

VerCom AI бол:
> **EzAdmin + Cafe24 MarketPlus-ийн "AI brain layer"** —
> бэлэн tool-уудын дээр business intelligence нэмэх decision layer.

Бид: **trend detection + sourcing + copywriting + decision-making**.
EzAdmin/Cafe24: **execution**.
