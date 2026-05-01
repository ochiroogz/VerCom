# 🔒 Brand Setup Checklist (Secure onboarding)

> **Зорилго**: 2 company (나무나 Women's + 미누하 Men's)-ийн мэдээллийг VerCom-д аюулгүй онбоардлах.
> **Заасан зам мөр нь**: Sensitive data нь зөвхөн local `.env`-д, public мэдээлэл нь Git-д commit хийж болно.
> **⚠️ STATUS (2026-05-01)**: Sensitive файлууд `docs/business-doc/` дотор аль хэдийн байршсан, тэр folder **`.gitignore`-т нэмэгдсэн** тул Git-т орохгүй. ID card / passport / bankbook / full 사업자등록증 файлуудыг chat-д **ХЭЗЭЭ Ч** хуулж бичихгүй.

---

## 🎯 Онбоардын 3-тир загвар

### Tier 1 — 🟢 Public (Git OK)
Доорх мэдээллийг **Git repo-д commit хийж болно**. Docs-д ч хуулж бичиж болно.

| Мэдээлэл | Хаана бичих |
|---|---|
| Brand нэр (public) | `docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md` |
| Brand logo (png/svg) | `assets/brands/{brand_code}/logo.png` |
| Target gender + age | 12-doc |
| Smart Store URL (public link) | 12-doc |
| Category focus | 12-doc |
| Competitor list | docs/competitors.md |
| Brand voice / tone notes | docs/brand-voice-{code}.md |

### Tier 2 — 🟡 Internal DB (masked)
Доорх мэдээлэл нь **MSSQL `Brands` хүснэгт**-д masked form-оор орно. Git-д commit НЭ хийнэ.

| Мэдээлэл | Хаана хадгалах |
|---|---|
| 사업자등록번호 | `Brands.BusinessRegNo` (e.g., `***-**-***1234`) |
| Tax type (간이/일반) | `Brands.TaxType` |
| 청년창업 면세 status | `Brands.YouthExempt` |
| Bank нэр (국민, 신한) | `Brands.BankName` |
| Company 대표자 | `Brands.Notes` (optional) |

### Tier 3 — 🔴 Secret (local `.env` only)
Доорх мэдээлэл нь **ЗӨВХӨН** local `.env`-д хадгалах. Chat-д хэзээ ч хуулж бичихгүй. Git-д огт commit хийхгүй.

| Мэдээлэл | `.env` key |
|---|---|
| Платформ login (ID) | `BRAND_{CODE}_{PLATFORM}_USERNAME` |
| Платформ password | `BRAND_{CODE}_{PLATFORM}_PASSWORD` |
| Банкны данс (бүрэн) | OS-level credential manager (.env-д бас ҮГҮЙ) |
| 공동인증서 | **Никогда** chat-д, local ONLY |
| OTP / 본인인증 token | **Никогда** chat-д |
| 인감 image | **OFFLINE** ONLY |

---

## 📋 Per-Brand onboarding checklist

Brand тус бүрд дараах алхмыг гүйцэтгэнэ. **나무나 (Women) эхлэн — pilot**.

### 나무나 (Women's / F_BRAND) — Pilot ⭐

#### ✅ Tier 1 (Git OK — аль хэдийн бичигдсэн)
- [x] Brand нэр: **나무나** (confirmed 2026-05-01)
- [x] Logo path: `docs/business-doc/나무나 구매/logo_tr.png` (gitignored, `brand_assets.get_brand_assets("F_BRAND")`-оор access)
- [ ] Target age group (e.g., "20-30s Korean women") — **waiting**
- [ ] SmartStore URL (public) — **waiting**
- [ ] Ably-д зориулсан category focus (원피스 / 상의 / 아우터) — `BRAND_F_ABLY_CATEGORIES` .env-д 전체,원피스,상의,하의,아우터 гэж defaulted
- [ ] 5-10 competitor brand жагсаалт — **waiting**
- [ ] Brand voice / tone description (캐주얼 / 럭셔리 / 걸리시) — **waiting**

#### ⏳ Tier 2 (DB entry — аль хэдийн seed-д оруулсан)
- [x] 사업자등록번호: **`***-**-****2577`** (masked)
- [x] Tax type: **간이과세자**
- [x] ActiveSince: **2025-05-26** (SmartStore registration date from 구매안전서비스 이용 확인증)
- [x] 대표자: **BAYARSAIKHAN NAMUUNDARI**
- [x] **`Brands.YouthExempt = true`** (청년창업 100% 세액감면, 5년, 조특법 §6)
- [ ] `Brands.BankName` (optional nice-to-have)

#### 🔒 Tier 3 (.env only — user fills local)
- [ ] `BRAND_F_SMARTSTORE_USERNAME` + `BRAND_F_SMARTSTORE_PASSWORD` — **LIVE, fill now**
- [ ] `BRAND_F_ABLY_USERNAME` + `BRAND_F_ABLY_PASSWORD` — after Ably 셀러스 승인
- [ ] `BRAND_F_ABLY_SELLER_ID` — after Ably seller onboarding

#### 🔐 Platform-specific first steps
- [x] **SmartStore LIVE** (2025-05-26, via 네이버파이낸셜 구매안전서비스)
- [ ] Ably 셀러스 가입 (파트너스 아님 — course W2 요점)
- [ ] Ably 승인 대기/Live 상태 → `BrandPlatforms.EntryStatus` update

---

### 미누하 (Men's / M_BRAND) — Phase 2B (later)

#### ✅ Tier 1 (Git OK — аль хэдийн бичигдсэн)
- [x] Brand нэр: **미누하** (Minuha, confirmed 2026-05-01)
- [x] Logo path: `docs/business-doc/미누하 구매/미누하.png` (gitignored, `brand_assets`-оор access)
- [ ] Target age group — **waiting**
- [ ] Category focus (men specific: 상의 / 바지 / 아우터 / 악세서리) — **waiting**
- [ ] 5-10 competitor brand жагсаалт — **waiting**
- [ ] Brand voice (스트릿 / 미니멀 / 캐주얼) — **waiting**

#### ⏳ Tier 2 (DB entry — аль хэдийн seed-д оруулсан)
- [x] 사업자등록번호: **`***-**-****0579`** (masked)
- [x] Tax type: **일반과세자** (부가세 환급 가능, 세금계산서 발행 의무)
- [x] ActiveSince: **2025-04-14** (Coupang safety cert date)
- [x] 대표자: **TUVDENDORJ MOLIGO OCHIR**
- [x] **`Brands.YouthExempt = false`**
- [ ] `Brands.BankName` (optional nice-to-have)

#### 🔒 Tier 3 (.env only)
- [ ] `BRAND_M_COUPANG_USERNAME` + `BRAND_M_COUPANG_PASSWORD` — **LIVE, fill now**
- [ ] `BRAND_M_COUPANG_VENDOR_ID` — Coupang WING vendor id
- [ ] `BRAND_M_11ST_USERNAME` + `BRAND_M_11ST_PASSWORD` — certificate present
- [ ] `BRAND_M_HIVER_USERNAME/PASSWORD` — after Hiver onboarding (Phase 2B)
- [ ] `BRAND_M_SMARTSTORE_USERNAME/PASSWORD` — after registering SmartStore for Men (planned)

#### 🔐 Platform-specific first steps
- [x] **Coupang LIVE** (2025-04-14, via 쿠팡이 safety cert)
- [x] **11번가 certificate present** (activity status TBD)
- [ ] Confirm 11번가 active listings (or request unlink if paused)
- [ ] Open Naver SmartStore for 미누하 (not yet registered) — part of Phase 2B
- [ ] 하이버 입점 신청 — 상품 20개+ 상 3개 이상 등록 (Course W3 기준)
- [ ] Men's 전용 촬영 — 실제 샘플 촬영 필수 (중국산 단순 사진 X)

---

## 💡 Надад одоо яг юуг chat-д бичих хэрэгтэй вэ?

### ✅ Аль хэдийн мэдсэн (docs/business-doc scan-аас)
- Brand нэр: **나무나** (F) + **미누하** (M)
- Owner нэр (공식): BAYARSAIKHAN NAMUUNDARI / TUVDENDORJ MOLIGO OCHIR
- 사업자번호 masked: `***-**-****2577` / `***-**-****0579`
- Tax type: 간이 (both)
- Live since: 2025-05-26 (F SmartStore) / 2025-04-14 (M Coupang)
- Address: 경기도 광주시 오포곡길34번길 23-16 202호 (shared)

### 🟢 Одоо шууд chat-д бичиж болно (docs шинэчлэхэд)
1. **Target audience** тус бүрийн товч тайлбар (age + style + persona)
2. **SmartStore URL** (public, 나무나)
3. **Coupang vendor URL** (public, 미누하)
4. **Category focus override** — default-оос өөр target category-тай бол
5. **Notable competitor** — 3-5 брэнд тус бүрд
6. **Brand voice** — chat-тэй аялгуу, стиль (e.g., "upbeat + 20s 한국어", "minimalist + 30s-40s")
7. **청년창업 면세 eligible?** Yes/No each brand (비수도권 + age<=34 at reg time)
8. **Bank нэр** only (e.g., "국민은행") — account number НЭ!

### 🔴 Chat-д бичихгүй — local `.env`-д шууд хуулах
- Платформ login credentials (SmartStore, Coupang, 11st, Ably, Hiver ...)
- Банкны бүрэн данс / 공동인증서 path
- OTP / 본인인증
- Full 사업자등록번호 (reveal only to auditor / platform registration flow)

---

## 🛡 .env хамгаалах зөвлөмж

### 1. File permissions
```powershell
# Admin PowerShell-д:
icacls "D:\VerticalCom\VerCom\.env" /inheritance:r /grant:r "${env:USERNAME}:(R,W)"
```

### 2. Backup protocol
- `.env`-ийг **local encrypted backup**-т (7-Zip AES-256) сар бүрд
- Cloud-д **никогда** upload хийхгүй
- GitHub private repo-д ч **никогда** (дараах `.gitignore` заавал хэрэгтэй):

### 3. Check `.gitignore`
```
# Already should have:
.env
.env.*
!.env.example
venv-core/
browser_data/
data/
logs/
```

### 4. Secret scanning (one-time check)
```powershell
# Check if .env has ever been committed
git log --all --full-history -- .env
# If any commits: rewrite history with BFG or filter-branch
```

---

## 📞 Гэнэтийн alert-ууд

Хэрэв дараах тохиолдолд ХУРДАН:

| Тохиолдол | Үйлдэл |
|---|---|
| `.env` accidentally committed | Immediately rotate ALL passwords + API keys |
| Phishing email (Ably/Hiver/Brandi) | Платформ-руу шууд URL-ээр нэвтрэх, email дотоод link-ээр ҮГҮЙ |
| Платформ-аас suspicious login alert | Platform-руу шууд нэвтрэх, password шинэчлэх, `.env` update |
| API key leak (Anthropic/Voyage) | Console-оос revoke + new key generate |

---

## 🔗 Related
- `.env.example` — Template structure
- `docs/business-knowledge/12-MULTI-BRAND-ARCHITECTURE.md` — Multi-tenant design
- `DATABASE_SCHEMA.sql` — Brands + BrandPlatforms хүснэгт
- `ROADMAP.md` — Pilot Women-first strategy
