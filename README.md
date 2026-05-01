# VerCom — Vertical Commerce AI Brain

> Корейн loft fashion vertical commerce-ийн **AI brain layer**.
> Phase 1 MVP: **Ably** платформоос trend detect + own SKU ranking monitoring.

[![Status](https://img.shields.io/badge/status-Phase_1_MVP-green)](#)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](#)
[![DB](https://img.shields.io/badge/DB-MSSQL_Express-orange)](#)
[![Browser](https://img.shields.io/badge/automation-Playwright_+_patchright-purple)](#)

---

## 📑 Documentation Index

| Файл | Зорилго |
|---|---|
| [`PRD.md`](./PRD.md) | Vision, MVP scope, tech stack, phase roadmap |
| [`AGENTS.md`](./AGENTS.md) | Phase 1 агентуудын interface, decision logic |
| [`ARCHITECTURE.md`](./ARCHITECTURE.md) | High-level diagram + folder layout + data flow |
| [`DATABASE_SCHEMA.sql`](./DATABASE_SCHEMA.sql) | MSSQL хүснэгтүүдийн definition |
| [`ENVIRONMENT.md`](./ENVIRONMENT.md) | OS / DB / Python / `.env` setup |
| [`docs/business-knowledge/`](./docs/business-knowledge/) | Бизнес процесс, sourcing pipeline, top exposure playbook |

---

## 🎯 Phase 1 MVP: 2 Agents Only

```
┌──────────────────────────────────────────────────────┐
│                                                      │
│   Ably Best 100  ──►  TrendHunter  ──►  MSSQL DB    │
│   (m.a-bly.com)        (hourly)         RankingSnap │
│                                                      │
│   MSSQL DB     ──►  RankingMonitor ──►  Email + DB  │
│   (snapshots)        (daily)            Status tag  │
│                                                      │
└──────────────────────────────────────────────────────┘
```

| Agent | Frequency | Job |
|---|---|---|
| `TrendHunter` | Цаг бүр | Ably Best 100 scrape, шинэ entrant detect |
| `RankingMonitor` | Өдөрт нэг | Velocity analysis: rising / sinking / hero tag |

---

## 📂 Folder Layout

```
VerCom/
├── README.md                  ← (энэ файл)
├── PRD.md                     ← Product requirements
├── AGENTS.md                  ← Agent specs
├── ARCHITECTURE.md            ← System architecture
├── ENVIRONMENT.md             ← Setup guide
├── DATABASE_SCHEMA.sql        ← MSSQL DDL
├── requirements.txt
├── .env.example
│
├── docs/business-knowledge/   ← BeoWolf course knowledge base
│   ├── 00-OVERVIEW.md
│   ├── 01-BUSINESS-MODEL.md
│   └── ... (10 files)
│
├── logs/                      ← (auto) Daily rotated logs
├── browser_data/              ← (auto) Playwright persistent profile
│
└── src/
    ├── db/
    │   └── db_manager.py      ← MSSQL CRUD (Products, RankingSnapshots, Logs)
    ├── tools/
    │   ├── platforms/
    │   │   └── ably_scraper.py    ← Patchright-based Ably scraper
    │   └── integrations/
    │       └── email_sender.py    ← SMTP alerts
    ├── agents/
    │   ├── trend_hunter.py        ← Hourly trend agent
    │   └── ranking_monitor.py     ← Daily velocity agent
    ├── tasks/
    │   ├── hourly_trend_scan.py        ← Win Scheduler entry-point
    │   └── daily_ranking_snapshot.py   ← Win Scheduler entry-point
    └── utils/
        ├── logging.py         ← loguru config
        └── stealth.py         ← Patchright + Korean locale helpers
```

---

## 🚀 Quick Start (5 минутад MVP-г ажиллуулах)

### 1. Python орчин бэлдэх

```powershell
cd D:\VerticalCom\VerCom
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
patchright install chromium
```

> Хэрэв `patchright install` амжилтгүй болвол `playwright install chromium`-аар орлуулна.

### 2. MSSQL Express суулгах

[ENVIRONMENT.md → §4 MSSQL Setup](./ENVIRONMENT.md#4-mssql-setup)-ийг дагана уу. Товчоор:

```sql
CREATE DATABASE VerCom COLLATE Korean_Wansung_CI_AS;
```

### 3. `.env` тохируулах

```powershell
Copy-Item .env.example .env
# дараа нь .env файлыг засна
```

### 4. DB schema apply хийх

```powershell
python -m src.db.db_manager init
python -m src.db.db_manager ping     # ↩ "OK"
```

### 5. TrendHunter гар аргаар турших

```powershell
# Headless биш горимоор (browser харагдана)
python -m src.agents.trend_hunter --limit 30 --no-email
```

✅ Хэрэв `Spotted` бараа DB-д орох ёстой:

```sql
SELECT TOP 10 * FROM Products ORDER BY UpdatedAt DESC;
SELECT TOP 10 * FROM RankingSnapshots ORDER BY SnapshotAt DESC;
```

### 6. RankingMonitor турших

```powershell
python -m src.agents.ranking_monitor --no-email
```

### 7. Windows Task Scheduler-д бүртгэх

[ENVIRONMENT.md → §5](./ENVIRONMENT.md#5-win-task-scheduler-setup)-г дагана.

* Hourly:
  `python -m src.tasks.hourly_trend_scan` — Every 1 hour
* Daily:
  `python -m src.tasks.daily_ranking_snapshot` — Daily 23:55 KST

---

## 🧪 Common Commands

| Command | Зорилго |
|---|---|
| `python -m src.db.db_manager init` | Schema apply (idempotent) |
| `python -m src.db.db_manager ping` | DB connection шалгах |
| `python -m src.tools.platforms.ably_scraper --limit 50 --out best.json --save-db` | Scraper standalone тест |
| `python -m src.agents.trend_hunter` | TrendHunter гар aargaar |
| `python -m src.agents.ranking_monitor --window-hours 24` | Daily report тест |
| `python -m src.tasks.hourly_trend_scan` | Scheduler entry-point дуурайн |
| `python -m src.tasks.daily_ranking_snapshot` | Daily entry-point дуурайн |

---

## 🛡️ Anti-Bot стратеги (Phase 1)

1. **patchright** автоматаар `navigator.webdriver`, font-fingerprint zsdarheen-ийг
   нуудаг.
2. **Persistent profile** (`./browser_data`) — Cloudflare cookie/token-ыг
   хадгална.
3. **Korean User-Agent + locale + timezone** ([utils/stealth.py](./src/utils/stealth.py)).
4. **Human-like scroll** — 8 pass, 0.9–1.8s random delay.
5. Block гарвал `_wait_for_human_or_content()` нь `RuntimeError` raise хийж
   email alert явуулна.

> **Phase 1-д Captcha solver АВАХГҮЙ.** Block гарвал `PLAYWRIGHT_HEADLESS=false`
> болгож гар аар нэг удаа login + verify хийнэ. patchright-ийн persistent profile
> нь дараа нь танхимыг асуудаггүй.

---

## 📈 Status Lifecycle (Products.Status)

```
Spotted ──► Rising  ──┐
   │                  ├──► Hero  (auto by RankingMonitor)
   │                  │
   └──► Sinking ◄─────┘
   │
   └──► Ignored  (manual)
```

| Status | Тайлбар | Тогтоосон |
|---|---|---|
| `Spotted` | TrendHunter Best 100-аас олж харсан | TrendHunter |
| `Rising` | 24 цагт +20 ба түүнээс илүү дээшилсэн | RankingMonitor |
| `Sinking` | 24 цагт -30 ба түүнээс бага унасан | RankingMonitor |
| `Hero` | 7 хоног дараалан top-30 (avg) — Phase 2-д ETF candidate | RankingMonitor |
| `Ignored` | Гар аар хасагдсан | Manual / Future Phase 2 agent |

---

## 🔮 Roadmap (PRD.md-аас)

* **Phase 1 (Week 1-2)** ✅ — TrendHunter + RankingMonitor + DB
* **Phase 2 (Week 3-5)** — SourcingPro (Sinsang visual match) + CopywriterAI (Claude Opus) + Hiver/Lookpin/4910 platforms
* **Phase 3 (Week 6-8)** — Cafe24 MarketPlus + EzAdmin + Coordi + Streamlit dashboard

---

## 🤝 Contributing & Convention

* Бүх Python код 3.11+ syntax (PEP 604, `slots=True`, `match`)
* Бүх public функц **type-hint**, **docstring** (Mongolian эсвэл Korean OK)
* Лог нь **loguru** дээгүүр явна — `print()` ашиглахгүй
* DB write бүр `tenacity` retry-тай
* Шинэ scraper нь `src/tools/platforms/`-д
* Шинэ agent нь `src/agents/` + `src/tasks/`-д тус бүрд entry-point

---

## ⚠️ Хүнтэй холбоотой үлдэгдэл (NOT automatable)

| Чиглэл | Хүн |
|---|---|
| Дондэмүн руу барааг авах | **사입삼촌 (Saip-uncle)** |
| Хадгалах гэрт байх дэглэм | Өөрөө / studio |
| Anti-bot зөгжсөн captcha | **Та өөрөө** (10 минутаар нэг л удаа) |

[`docs/business-knowledge/02-SOURCING-PIPELINE.md`](./docs/business-knowledge/02-SOURCING-PIPELINE.md) дотор дэлгэрэнгүй.

---

## 📜 License

Private (BeoWolf project). Тарааж бүү уу.
