# 📚 BeoWolf (버월프) Business Knowledge Base

> **Эх сурвалж**: Notion дахь бүтэн "버월프" курсын материал, вебинарын нууц материалууд (2025-04 байдлаар)
> **Зорилго**: VerCom AI-Agent-уудын бүх decision logic-ийн ground truth.
> Кодоор шийдвэр гаргахдаа эхлээд ЭНД хайж reference хийнэ.

---

## 🎯 Бизнесийн мөн чанар (One-line definition)

> **"Зураг авалт шаардлагагүй (촬영 필요없는) автомат загварын vertical commerce — Хятад/Дондэмүний бөөнөөс нөөц-эрсдэлгүйгээр Солонгосын олон платформд (Ably, Hiver, Lookpin, 4910, 지그재그, 브랜디, 스마트스토어) зэрэг борлуулна."**

Энэ нь "Ably scraper хийгээд тэр бол" гэсэн нарийн scope биш — **бүхэл бүтэн загварын е-commerce импери** юм.

---

## 📂 Энэ хавтасны бүтэц

| Файл | Агуулга |
|------|---------|
| `00-OVERVIEW.md` | (Энэ файл) Ерөнхий тойм |
| `01-BUSINESS-MODEL.md` | "No-photo automation" загварын мөн чанар, орлогын урсгал |
| `02-SOURCING-PIPELINE.md` | 신상마켓 (Sinsang) + 어그시장 (Eosa) + Хятад → 사입삼촌 (Saip-uncle) → ачих |
| `03-PLATFORM-MATRIX.md` | 7 платформын онцлог, upload стратеги, ranking логик |
| `04-INVENTORY-RISK-MODEL.md` | Нөөцийн эрсдэлийг 0 болгох "2 size trick" |
| `05-TOP-EXPOSURE-PLAYBOOK.md` | 코디(coordi) + 기획전(planning) ашиглан ranking авах нь |
| `06-EXISTING-TOOLS.md` | EzAdmin, Cafe24 MarketPlus, 사입삼촌 — аль хэсгийг "build" хийхгүй "buy" |
| `07-REVENUE-TIERS.md` | Сард 5M → 10M → 30M → 100M → 300M ₩ — үе шат бүрийн тактик |
| `08-AI-AUTOMATION-OPPORTUNITIES.md` | Энэ бүхэн дотроос AI/Agent **хаана** жинхэнэ value нэмэх вэ |

---

## 🔑 5 хамгийн чухал ойлголт (TL;DR)

### 1. Энэ нь "scraper төсөл" биш, "operations stack" төсөл
Ably-аас trend татах нь зөвхөн pipeline-ийн **эхлэлийн 5%**. Үлдсэн 95% нь:
- Sourcing (신상마켓 ranking + Хятад benchmark)
- 사입삼촌 (offline хүн — automation хийх боломжгүй)
- Multi-platform listing (7 платформ, тус бүр өөрийн дүрэмтэй)
- 코디(coordi) контент (DOL хэлбэрийн листинг)
- Inventory transition (Sinsang → Хятад)
- CS, дугаарлалт, нөөц удирдлага

### 2. "사입삼촌" (Saip-uncle) бол replace хийх боломжгүй human node
Дондэмүн дэх бөөний агуулахуудаас бараа авч ирэх нь **зөвхөн орон нутгийн харилцаатай хүн** хийдэг. Энэ pipeline-аас үргэлж dependency байх болно — бид зүгээр л захиалгын мэдээллийг тэдэнд илгээдэг "messaging node" зурна.

### 3. **EzAdmin + Cafe24 MarketPlus** аль хэдийнээ "auto-upload" асуудлыг шийдсэн
Тиймээс Playwright-ээр Ably-руу login хийгээд бараа upload хийх **код бичих хэрэггүй**. Бид:
- Smart Store-д 1 удаа upload
- Cafe24 MarketPlus → Hiver/Ably/Lookpin/지그재그-руу автоматаар тараах

→ Бидний AI-ийн үүрэг бол **upload tool** биш, **decision tool** болох ёстой.

### 4. Inventory model = "Үе шаттай шилжилт"
```
Стейж 1: Sinsang on-demand (нөөц 0)
   ↓ 1-2 долоо хоног борлуулалт тогтворжсон үед
Стейж 2: Sinsang stocked (нөөц = 1 долоо хоногийн)
   ↓ Ranking-д орох үед
Стейж 3: Хятад арилжаа (хямд, өндөр маржин)
   + Размер-ыг 4-өөс 2 болгох (S/M=L, L/XL=2XL)
```
Энэ "stage detection" нь яг AI хийх ёстой ажил.

### 5. Ranking = "코디 + 기획전" (FREE channels first)
- Платформ бүр **үнэгүй коди upload tool**-той
- Ably-д хязгааргүй коди upload (зураг арай өөрчилбөл duplicate-аар тооцохгүй)
- 기획전(MD planning event)-д орвол меин page-д гарна
- Зар (광고) нь зөвхөн **2-р шатанд**, бараа аль хэдийн "spike" авсны дараа

---

## 🚦 Дараагийн алхам

1. `01-BUSINESS-MODEL.md`-ээс эхлээд бүх 8 файлыг уншина уу.
2. `08-AI-AUTOMATION-OPPORTUNITIES.md`-д тулгуурлан **PRD-г шинэчлэх**.
3. Шинэ архитектурын саналыг эцсийн байдлаар батлуулна.
