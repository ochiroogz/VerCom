# 03 — 7 Korean Vertical Commerce Platform Matrix

## 🎯 Платформын тойм матриц

| # | Платформ | Зорилтот үзэгчид | Ranking Логик | Гол шинж | Listing Tool |
|---|----------|-----------------|---------------|----------|--------------|
| 1 | **Smart Store** | Бүх насны бөөн | Naver SEO | **Master listing** хийдэг | Naver SmartStore admin |
| 2 | **Hiver (하이버)** | 20-30s эрэгтэй | non-SEO, sales velocity | Кодиоор гол | Cafe24 MarketPlus |
| 3 | **Lookpin (룩핀)** | 20s эрэгтэй | SEO + sales | "뭉텅이" нэрлэх стиль | Cafe24 MarketPlus |
| 4 | **4910** | 20-30s эрэгтэй (бренд) | Sales-focused | Кодид хязгаар байхгүй | Cafe24 MarketPlus |
| 5 | **Ably (에이블리)** | 10-20s эмэгтэй | Algorithmic | **Эмэгтэй зах зээлийн 70%** эзэлдэг. ⚠️ **"Ably 셀러스" (not 파트너스)** руу орох | Cafe24 MarketPlus |
| 6 | **지그재그** | 20s эмэгтэй | Algorithmic + sales | "직진배송" (express ship) ranking гол | Cafe24 MarketPlus |
| 7 | **브랜디** | 10-20s эмэгтэй | Algorithmic + sales | "하루배송" (one-day) ranking гол | Cafe24 MarketPlus |

---

## 📝 Платформ бүрийн нэр өгөх (작명) дүрэм

### Smart Store
- **SEO + Naver-style**
- Гол түлхүүр үг + урт нэр

### Hiver, 4910, 지그재그, 브랜디
- **non-SEO** (key word stuffing ажиллахгүй)
- Жишээ: `"투 핀턱 슬랙스 와이드 오버핏 3color 부츠컷"`
- "Тусгай шинж + main keyword" эхэнд тавина
- Ranking бараануудын нэрийн хэсгийг хослуулан зээлдэг

### Lookpin
- **SEO** (Naver-тэй адил)
- Стандалон keyword цуглуулах:
  `"바람막이, 윈드브레이커, 집업, 자켓, 야상"`
- Эхний keyword хамгийн их жинтэй

### Ably
- **Visual + emoji**
- 10s-20s emoji амьдралын зурагтай таарна
- ✨🌟💖 шиг "blingbling" emoji ашиглана

---

## 🚀 Ranking хүлээж авах гол арга — "코디 + 기획전" (FREE channels first)

### 1. 코디 (Coordi / Style post)
DOL хэлбэрийн style post — олон тооны бараа таглатай.

| Платформ | Долоо хоногт upload хязгаар |
|---|---|
| Lookpin | 2 |
| Hiver | 1 |
| 4910 | **Хязгааргүй** ⭐ |
| Ably | **Хязгааргүй** (гэвч duplicate algorithm-аар delete-дэг — background, pose-ийг өөрчлөх) ⭐ |

**Шинэ seller-д урамшуулал**: Эхний саруудад coordi limit нэмэгддэг → энэ боломжийг ашиглах ёстой.

### 2. 기획전 (Planning Event)
MD-ийн бэлтгэдэг banner. Үнэгүй буюу хямд (5,000 ₩-аас доош seller burden) хэвлэлтэд орвол **гол banner**-аас authority traffic ирдэг.

**Орох шалгуур**:
- Seller burden < 5,000 ₩ + main banner exposure
- Эсвэл seller burden ~ 2,000 ₩ + sub banner

### 3. Community engagement (зөвхөн Ably)
- 게시물 + 투표 + Review point
- Бусад posts-ын comment-д "infiltrate" → product tag хийж traffic татах
- "**Бусад брэндтэй цуг харьцуулах**" нь арилжааны бус, real-review харагдана

### 4. 직진배송 / 하루배송 (Express delivery)
- 지그재그-д ranking-д 95% нь 직진배송 бараанууд
- 브랜디-д 하루배송 ашиглавал sales velocity 5-10x болдог
- → Бараа аль хэдийн "proven" болсон үе л шилжүүлэх
- **Course Week 3 concrete trigger**: `natural_sales >= 3-5/day` → 직진/하루 입고

---

## 📥 Platform entry sequence (Course Week 2 нэмэлт)

### Эрэгтэй хувцас
```
Step 1: 하이버 (Hiver)     ← 진입 (20+ products, 3+ selling)
Step 2: 4910               ← 실적 확보 후
Step 3: 룩핀 (Lookpin)     ← 실적 확보 후
```

### Эмэгтэй хувцас
```
Step 1: 에이블리 셀러스     ← 진입 (셀러스, 파트너스 NO)
Step 2: 브랜디 (Brandi)    ← 실적 확보 후
Step 3: 지그재그 (Zigzag)   ← 실적 확보 후
```

### Entry 기준
- **4910 / 룩핀 / 브랜디 / 지그재그**: 상품 20개 이상 등록 + 꾸준히 판매되는 상품 3개 이상
- **Ably 셀러스**: 초기 장벽 낮음 (courses추천: 최초 진입 플랫폼)
- **Hiver**: 남성 최초 진입 권장 (photo 심사 까다로움 → 실제 촬영 필수)

---

## 🔍 AI боломж энэ stage-д

| Үйл ажиллагаа | AI value level | Tool stack |
|---|---|---|
| Платформ бүрийн "Ranking Top 100" scraping | ⭐⭐⭐⭐⭐ | Playwright + headless |
| Бараа нэрийг платформ бүрд хөрвүүлэх | ⭐⭐⭐⭐⭐ | LLM (Claude Opus 4.7 — Korean) |
| 코디 post-ыг автоматаар үүсгэх | ⭐⭐⭐⭐ | LLM + image gen |
| 기획전 boost detection | ⭐⭐⭐⭐ | Daily monitoring + LLM analysis |
| Community comment / review-ийн AI бичих | ⚠️⚠️ ESG concern | LLM (carefully) |
| Ranking-ыг daily snapshot-аар хадгалах | ⭐⭐⭐⭐⭐ | DB + Time series |
