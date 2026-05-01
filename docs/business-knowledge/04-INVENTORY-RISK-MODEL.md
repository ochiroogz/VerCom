# 04 — Нөөцийн эрсдэлийг 0 болгох "2-size trick"

## 💎 Гол санаа

> **Дондэмүний 신상마켓 өөрөө нөөцийн эрсдэлийг үүрдэг.** Бид зүгээр л захиалга авмагц 사입삼촌-руу мэдэгдэж бараа авч ирдэг.

Энэ нь буюу:
- **Stage 1**-д бид 0 нөөцтэй ажилладаг.
- Тэр болтол MFI (메인 효자 상품) олох гэж шалгана.

---

## 📈 3-Stage Inventory Transition Model

### Stage 1: On-demand (нөөц = 0)
- Sinsang-д захиалга бүр өгдөг
- Маржин: 25-35%
- Lead time: 1-2 хоног

### Stage 2: Sinsang stocked (нөөц = 1 долоо хоног)
**Trigger**: Бараа 7 хоногийн турш өдөрт 1-2 ширхэг тогтмол борлогдсон бол.

- 14 ширхэгийн (1 долоо хоногийн) нөөц авах
- Lead time: 0 хоног (ачих хийсэн)
- Sales velocity ↑ → ranking ↑ цалинт болно

### Stage 3: China + 2-Size SKU (нөөц = 2 долоо хоног, өндөр маржин)
**Trigger**: Бараа аль хэдийн ranking-д орсон, өдөрт 5+ борлогдож байгаа бол.

- Хятадаас 14 хоногийн нөөц авах
- Маржин 50-70%-д хүрнэ
- **Гол хитч**: Хэмжээний эрсдэл

---

## 🎯 "2-Size Trick" — 4 size → 2 size compression

### Асуудал
Хятадаас бөөн авахад S/M/L/XL гэсэн 4 хэмжээ бүгдийг авч болохгүй (нөөц too risky).

### Шийдэл
**Sinsang sizing chart-ыг өөрчилнө**:

```
[Хуучин]
S   M   L   XL
1cm 1cm 1cm   ← Нэг хэмжээ хооронд 1cm зөрөө

[Шинэ — DOL хэлбэрийн өөрчлөлт]
S = M (1cm difference)
L = XL (1cm difference)
```

### Хятадаас сайп хийх стратеги
- **S/M хоёрыг**: Хятад "L" хэмжээ нэг тийш = Korean S, M
- **L/XL хоёрыг**: Хятад "2XL" = Korean L, XL
- Size tag нь устгана (зөвхөн measurement chart-аар хэрэглэгч таних)

### Үр дүн
- 4 SKU → **2 SKU only**
- Нөөцийн эрсдэл ~50% буурч
- Хэрэглэгч мэдэхгүй (sizing chart-аас зөвхөн хэмжээ харагддаг)

---

## 📊 Stage transition decision logic (AI implementable)

```python
# Pseudocode
def decide_stage(product):
    last_7_days_sales = get_sales_last_7_days(product)
    last_30_days_sales = get_sales_last_30_days(product)
    current_ranking = get_ranking(product)
    
    if last_7_days_sales >= 7 and product.stage == 1:
        # Daily 1+ for a week → Stage 2
        return Action.STOCK_FROM_SINSANG(qty=14)
    
    if (current_ranking <= 100 and 
        last_30_days_sales >= 100 and 
        product.stage == 2):
        # Ranked + proven sales → Stage 3
        return Action.SOURCE_FROM_CHINA(
            qty=14_days_worth,
            sizes=compress_to_2_sizes(product.sizes)
        )
    
    if last_30_days_sales < 30 and product.stage > 1:
        # Sales dropping → DOWNGRADE
        return Action.DOWNGRADE_STAGE(product)
```

---

## 🔍 AI боломж энэ stage-д

| Үйл ажиллагаа | AI value | Tool stack |
|---|---|---|
| Stage transition decision | ⭐⭐⭐⭐⭐ | Rule engine + LLM judgment |
| Sales velocity prediction | ⭐⭐⭐⭐ | Time series ML |
| Хятад counterpart визуал хайлт | ⭐⭐⭐⭐⭐ | Multimodal LLM (Gemini Pro Vision) |
| Sizing chart automatic regen | ⭐⭐⭐ | Template + LLM |
| **"Гэнэт зогсох" warning** | ⭐⭐⭐⭐⭐ | Anomaly detection |

---

## ⚠️ Үе шатанд таарсан "ажил гацах" асуудал

### 입고지연 (Stocking delay) хариу үйлдэл
1. Vendor-аас яг хэдэн өдрийн саатал гэж тодруулах
2. Бүх affected захиалгад **гар утсаар (KakaoTalk)** уучлал гуйх
3. **가송장** (fake tracking) ашиглан → "ачигдсан" гэж бүртгэх (ranking защита)
4. Хэрэв бараа давхар олж чадахгүй бол → **similar product replace** (Sinsang/Хятад дотроос дахин хайж олох)

### 가송장 (Fake tracking) ашиглах нь
- Платформ дээр нэг нэг бараар auto-detection хийдэггүй
- Хэрэглэгч клейм олон удаа давтсан үед л headquarter асуудал гаргадаг
- → Зэрэгцэн ажиллагч AI agent-аар: "Risk too high for this SKU" detect хийнэ
