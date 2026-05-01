# 12 — Multi-Brand Architecture

> **Зорилго**: VerCom-ийг ганц brand scope-оос **2 company / 2 brand-д зэрэг үйлчлэх multi-tenant hub** болгож өргөтгөх.
> **Ажлын загвар**: `나무나 (Women)` + `미누하 (Men)` — нэг codebase, тусдаа data + credentials.
> **Pilot first**: `나무나` Women's brand Ably-д — Phase 1-ийг яг тэр brand-д зориулж хийсэн.
> **Created**: 2026-05-01
> **Last updated**: 2026-05-01 (confirmed real brand info from `docs/business-doc/`)
> **Companion doc**: [13-DUAL-BUSINESS-MODEL.md](13-DUAL-BUSINESS-MODEL.md) — 구매대행 + vertical хосолсон моделын тайлбар

---

## 🏷 Brand identity (confirmed 2026-05-01)

| Attribute | `F_BRAND` — Women's | `M_BRAND` — Men's |
|-----------|---------------------|-------------------|
| **Brand name (Korean)** | **나무나** | **미누하** |
| **Brand name (Romanized)** | NamuNa | Minuha |
| **Target** | Women's fashion | Men's fashion |
| **Business owner (공식)** | BAYARSAIKHAN NAMUUNDARI | TUVDENDORJ MOLIGO OCHIR |
| **사업자등록번호 (masked)** | `***-**-****2577` | `***-**-****0579` |
| **Address (공통)** | 경기도 광주시 오포곡길34번길 23-16 202호 | (같음) |
| **Tax type** | 간이과세자 | **일반과세자** |
| **청년창업 면세** | ✅ **YES** (100%, 5년, 조특법 §6) | ❌ No |
| **Live platforms (today)** | Naver SmartStore (2025-05-26~) | Coupang (2025-04-14~) + 11번가 |
| **Planned vertical entry** | Ably → Brandi → Zigzag | Hiver → 4910 → Lookpin |
| **Current business model** | 구매대행 (Chinese purchase agent) | 구매대행 |
| **Future business model** | + Vertical commerce (sourcing hybrid) | + Vertical commerce |
| **Brand assets folder** | `docs/business-doc/나무나 구매/` (gitignored) | `docs/business-doc/미누하 구매/` (gitignored) |

> ⚠️ **Sensitive files** — ID cards, passports, bank books, full 사업자등록증 images are stored locally in `docs/business-doc/` which is **gitignored** and must never be exposed.

---

## 🎯 Яагаад multi-brand хэрэгтэй вэ

### Бизнесийн бодит байдал
- Хэрэглэгч 2 бие даасан company-тай:
  - **미누하 (Minuha)** — Men's brand, 미누하 사업자 under TUVDENDORJ MOLIGO OCHIR
  - **나무나 (NamuNa)** — Women's brand, 나무나 사업자 under BAYARSAIKHAN NAMUUNDARI
- Тус бүр нь:
  - Naver Smart Store-д бие даасан дэлгүүр (Women's аль хэдийн LIVE, Men's хараахан reg хийгээгүй)
  - Coupang-д бие даасан дэлгүүр (Men's хэдийн LIVE)
  - Тусдаа банкны данс
  - Тусдаа 사업자등록증 (business registration)
  - Тусдаа tax classification:
    - 나무나 = **간이과세자** + **청년창업 100% 면세** (5년, 2025-05-26부터)
    - 미누하 = **일반과세자** (부가세 환급 가능)
  - Тусдаа platform entry order (Course Week 2)

### Course Week 2-тай шууд уялдаа

Course-аас гарсан platform entry order нь яг 2-brand загварыг тэмдэглэдэг:

```
미누하 (Men's):   하이버 → 4910 → 룩핀
나무나 (Women's): 에이블리 셀러스 → 브랜디 → 지그재그
```

Эдгээр 2 track **зэрэгцэн ажилладаг** — агент хоёулах-д зориулан scale хийх ёстой.

---

## 🏗 Technical Architecture

### Data segregation (multi-tenant)

```
┌───────────────────────────────────────────────────────────┐
│                      VerCom Core                          │
│  (scraper, LLM, DB, rule engine, alerts — ГАНЦ codebase)  │
└───────────────────┬───────────────────────────────────────┘
                    │
     ┌──────────────┼──────────────┐
     │              │              │
     ▼              ▼              ▼
┌─────────┐   ┌──────────┐   ┌─────────────┐
│ 미누하 │   │ 나무나  │   │ Cross-Brand │
│ (Men)   │   │ (Women)  │   │ analytics   │
└─────────┘   └──────────┘   └─────────────┘
     │              │
     ▼              ▼
[M products]  [F products]   ← BrandID FK scoped
[M snapshots] [F snapshots]
[M orders]    [F orders]
[M bank A/C]  [F bank A/C]
```

### Ер нь байгаа 3 үндсэн data separation pattern:

1. **Row-level security**: Бүх business table-д `BrandID` column + query-д заавал `WHERE BrandID = ?`
2. **Credential isolation**: `.env`-д brand-бүрийн login credentials тусдаа namespace-д (`BRAND_M_*`, `BRAND_F_*`)
3. **Rule engine scoping**: Brand тус бүр өөрийн entry platform order, pricing rules, CS tone зэрэгт тохирсон rule set-тэй

---

## 📐 Database Schema Changes

### New tables

#### `Brands` — Brand/company registry

| Column | Type | Description |
|---|---|---|
| `BrandID` | INT PK | Auto-increment |
| `BrandCode` | NVARCHAR(20) UNIQUE | `M_BRAND`, `F_BRAND` (internal, referenced in code) |
| `BrandName` | NVARCHAR(100) | Public brand name (e.g., "BrandNameMen") |
| `TargetGender` | NVARCHAR(10) | `men` / `women` / `unisex` |
| `CompanyName` | NVARCHAR(200) | 사업자 법인명 (사업자등록증 상의 이름) |
| `BusinessRegNo` | NVARCHAR(50) | 사업자등록번호 (encrypted эсвэл masked) |
| `TaxType` | NVARCHAR(20) | `간이` / `일반` |
| `YouthExempt` | BIT | 청년창업 세액감면 eligible |
| `BankName` | NVARCHAR(100) | 국민은행 / 신한은행 etc. (acct number энд БИШ) |
| `SmartStoreURL` | NVARCHAR(500) | Public дэлгүүр URL |
| `ActiveSince` | DATE | Launch date |
| `Status` | NVARCHAR(20) | `Active` / `Paused` / `Archived` |
| `CreatedAt`, `UpdatedAt` | DATETIME2 | Audit |

#### `BrandPlatforms` — Per-brand platform enrollment

| Column | Type | Description |
|---|---|---|
| `BrandPlatformID` | INT PK | |
| `BrandID` | INT FK | → Brands |
| `Platform` | NVARCHAR(50) | `ably`, `hiver`, `4910`, `lookpin`, `brandi`, `zigzag`, `smartstore` |
| `SellerID` | NVARCHAR(100) | Platform-specific seller/shop ID |
| `EntryStatus` | NVARCHAR(30) | `Planned`, `Applied`, `Pending`, `Live`, `Paused`, `Rejected` |
| `LiveSince` | DATE | |
| `PriorityRank` | INT | 1=первый entry, 2=second, ... |
| `Notes` | NVARCHAR(MAX) | |

### Existing tables — `BrandID` FK нэмнэ

- `Products.BrandID` (NULL → NOT NULL after backfill)
- `RankingSnapshots.BrandID` (NULL — Ably public data тул optional)
- `ProductContent.BrandID`
- Future: `Orders.BrandID`, `CSMessages.BrandID`

### Queries хэрхэн өөрчлөгдөх вэ

**Before** (single-brand):
```sql
SELECT * FROM Products WHERE Status = 'Spotted';
```

**After** (multi-brand):
```sql
SELECT p.*, b.BrandName
  FROM Products p
  JOIN Brands b ON p.BrandID = b.BrandID
 WHERE p.Status = 'Spotted' AND b.BrandCode = @BrandCode;
```

---

## 🔐 Credential Management Strategy

### Three-tier secret storage

```
┌─────────────────────────────────────────────────────────┐
│ TIER 1 — .env (local, gitignored)                       │
│ Platform login credentials, API keys, bank account nums │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│ TIER 2 — MSSQL Brands table (masked business info)      │
│ BusinessRegNo (last 4 orны), bank name, tax type        │
└─────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────┐
│ TIER 3 — Public docs                                     │
│ Brand name, target gender, Smart Store URL, categories  │
└─────────────────────────────────────────────────────────┘
```

### `.env` namespace convention

```env
# Brand-scoped prefix: BRAND_{CODE}_{CREDENTIAL}
BRAND_M_ABLY_USERNAME=...
BRAND_M_ABLY_PASSWORD=...
BRAND_M_HIVER_USERNAME=...
# ...
BRAND_F_ABLY_USERNAME=...
BRAND_F_ABLY_PASSWORD=...
# ...
```

Agents нь `os.getenv(f"BRAND_{brand_code}_{platform}_USERNAME")`-ээр динамик load хийнэ.

---

## 🤖 Agent Patterns

### Multi-brand TrendHunter

```python
# CLI
python -m src.tasks.hourly_trend_scan --brand F_BRAND  # Women's
python -m src.tasks.hourly_trend_scan --brand M_BRAND  # Men's
python -m src.tasks.hourly_trend_scan --all-brands     # Both

# Win Task Scheduler: 2 scheduled task
#  - VerCom-HourlyScan-F  (every hour, --brand F_BRAND)
#  - VerCom-HourlyScan-M  (every hour + offset, --brand M_BRAND)
```

### Brand-aware rule engine

Course rules нь ихэнхдээ brand-neutral. Гэхдээ зарим rule нь gender-specific:

- **Platform entry order**: Men vs Women өөр
- **Pricing progression**: Brand-specific multiplier байж болно (future)
- **Coordi strategy**: Men = 4910 focus, Women = Ably focus
- **CS tone**: Brand voice өөр байж болно

Rule engine-д `brand_context` параметр нэмнэ:
```python
rules.suggest_platform_entry(brand=brand.target_gender)
```

### Cross-brand analytics

`Dashboard` тус бүрт:
- Per-brand tab (revenue, rankings, alerts)
- Consolidated tab (total revenue, cross-brand learnings)

---

## 📋 Pilot strategy: Women-First

**Decision (2026-05-01)**: 나무나 (Women's) нь MVP pilot. Яагаад:

1. **Phase 1 tried Ably only** — бид яг Women's platform дээр 1 долоо хоногийн stable data-тай болно.
2. **Ably entry barrier хамгийн доогуур** (셀러스 program).
3. **쿠팡 photo trick** (course-аас) women's хувцасны photo workflow-д илүү таарна.
4. **SourcingFilter accuracy-ийг нэг brand дээр сайн tune** хийж дараа нь Men-rud scale хийх нь safer.

### Pilot rollout timeline

```
Week 1   → Phase 1 go-live (Ably, Brand F only)
Week 2-3 → Phase 1.5 rule layer (Brand F only)
Week 4-5 → Phase 2A decision layer (Brand F only)
Week 6   → ⭐ Add 미누하 (Men's) — refactor agents to multi-brand
Week 7-8 → 미누하 platforms: 하이버 → 4910
Week 9+  → Phase 2B full multi-brand mode
```

### Код дахь "pilot mode"

```python
# Phase 1 (pilot): zөвхөн 나무나, BrandID автоматаар lookup
DEFAULT_BRAND = os.getenv("DEFAULT_BRAND", "F_BRAND")
```

Phase 2A хүртэл бүх агент `--brand` flag-гүй ажиллахад default-оор 나무나 рүү.

---

## 🎛 Per-brand platform matrix (confirmed state 2026-05-01)

Энэ матриц нь `BrandPlatforms` хүснэгтийн **business-side view** (бодит certificate-үүд дээр тулгуурласан):

| Platform | 나무나 (Women) | 미누하 (Men) |
|---|---|---|
| Naver Smart Store | ✅ **LIVE 2025-05-26** (primary revenue) | 📋 Planned (not yet registered) |
| Coupang | 📋 Planned | ✅ **LIVE 2025-04-14** (primary revenue, 구매대행) |
| 11번가 | 📋 Planned | ✅ Live (cert present — activity TBD) |
| 에이블리 셀러스 (Ably) | 🔄 **Phase 1 pilot target** | - |
| 브랜디 (Brandi) | 📋 Phase 1.5 | - |
| 지그재그 (Zigzag) | 📋 Phase 1.5 | - |
| 하이버 (Hiver) | - | 🔄 Phase 2B (first men vertical entry) |
| 4910 | - | 📋 Phase 2B (after Hiver) |
| 룩핀 (Lookpin) | - | 📋 Phase 3 (strict entry criteria) |

**Legend**: `✅ Live` / `🔄 Current sprint` / `📋 Planned` / `-` N/A

### Activity bias — what this tells us
- **Women's brand** revenue flows через SmartStore today. AI scraping Ably нь **listing expansion** — өөр platform дээр шинээр орж revenue diversification хийх зорилготой.
- **Men's brand** revenue flows через Coupang today (구매대행 loop). Vertical commerce entry (Hiver) нь **Phase 2B** deferred. Үүний оронд эхний ээлжинд **Coupang listing automation**-ийг сайжруулах боломж байна.

---

## 🔄 Migration Path

Одоо байгаа data-г multi-brand-д шилжүүлэх нь straightforward (Phase 1-д бараг data байхгүй):

```sql
-- 1. Insert seed brands (actual values)
INSERT INTO Brands (BrandCode, BrandName, TargetGender, BusinessRegNo, TaxType, YouthExempt, Status, ActiveSince) VALUES
    ('F_BRAND', N'나무나', 'women', N'***-**-****2577', N'간이', 1, 'Active', '2025-05-26'),
    ('M_BRAND', N'미누하', 'men',   N'***-**-****0579', N'일반', 0, 'Active', '2025-04-14');

-- 2. Backfill existing Ably data to 나무나
UPDATE Products 
   SET BrandID = (SELECT BrandID FROM Brands WHERE BrandCode = 'F_BRAND')
 WHERE SourcePlatform = 'ably';

UPDATE RankingSnapshots
   SET BrandID = (SELECT BrandID FROM Brands WHERE BrandCode = 'F_BRAND')
 WHERE Platform = 'ably';

-- 3. Make BrandID NOT NULL (after backfill)
ALTER TABLE Products ALTER COLUMN BrandID INT NOT NULL;
ALTER TABLE Products ADD CONSTRAINT FK_Products_Brand 
    FOREIGN KEY (BrandID) REFERENCES Brands(BrandID);
```

---

## ⚠️ Risks + mitigations

| Risk | Mitigation |
|---|---|
| Brand бүрийн рейтинг тусдаа байх тул scraping 2x өсөх | Rate limit per-brand + staggered scheduling (Brand F on :00, Brand M on :30) |
| Credential confusion → wrong login | Strict `.env` namespacing + test coverage |
| Cross-brand data leak (나무나 SKU 미누하-д харагдах) | Row-level security pattern, query helper function |
| Single-brand assumption код-д scatter байж болно | Incremental refactor + unit test every agent with multi-brand fixture |
| Tax cross-pollination | Агент бүрт brand boundary чанга мөрдөх, report never aggregate unless requested |

---

## 🔗 Related docs
- `11-BUSINESS-RULES-DB.md` — Brand-neutral rules сан
- `03-PLATFORM-MATRIX.md` — Platform онцлог (гендер split-тэй)
- `BRAND-SETUP-CHECKLIST.md` — Credentials + info gathering secure flow
- `ROADMAP.md` — Pilot-first timeline
- `.env.example` — 2-brand template
