"""Unit tests for MorningBrief agent.

Бүх тестийн DB-г `conftest`-ийн `fake_db` fixture-ээс гадуур, энгийн в-памяти
dict-based query stub-аар орлуулна. MorningBrief нь SQL-ийг `query_dict`-аар
дуудан хариу shape-тэй dict list хүлээдэг тул stub нь query pattern-уудыг
match хийж scripted data буцаана.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import MagicMock

# Stub heavy deps before import
for _n in ("pyodbc",):
    if _n not in sys.modules:
        sys.modules[_n] = MagicMock(name=_n)
for _p in ("playwright", "playwright.sync_api",
           "patchright", "patchright.sync_api"):
    if _p not in sys.modules:
        sys.modules[_p] = MagicMock(name=_p)
if "emails" not in sys.modules:
    sys.modules["emails"] = MagicMock(name="emails")


import pytest  # noqa: E402

from src.agents.morning_brief import (  # noqa: E402
    BigMove,
    BriefReport,
    MorningBrief,
    NewEntrant,
    SeasonalBreakdown,
    SystemHealth,
    render_html,
    render_plaintext,
)


# ---------------------------------------------------------------------------
# Scripted DB — answers a few matching substrings
# ---------------------------------------------------------------------------
class ScriptedDB:
    def __init__(
        self,
        new_entrants=None,
        big_moves=None,
        seasonal=None,
        health=None,
        verdicts=None,
        keywords=None,
        active_hours=20,
    ):
        self.new_entrants = new_entrants or []
        self.big_moves = big_moves or []
        self.seasonal_row = seasonal
        self.health_row = health or {
            "snapshots": 240, "distinct_products": 80,
            "errors": 0, "last_age_min": 30,
        }
        self.verdicts = verdicts or {}
        self.keywords_map = keywords or {}
        self.active_hours = active_hours
        self.logs = []

    def query_dict(self, sql: str, params: tuple = ()) -> list[dict]:
        s = sql.strip()
        if "candidates" in s and "BestRank" in s:
            return self.new_entrants
        if "pairs" in s and "Delta" in s:
            return self.big_moves
        if "IncCount" in s:
            return [self.seasonal_row] if self.seasonal_row else []
        if "snapshots_24h" in s or "distinct_products" in s or "Snapshots" in s and "errors" in s.lower():
            return [self.health_row]
        if "snapshots" in s.lower() and "errors" in s.lower() and "last_age_min" in s.lower():
            return [self.health_row]
        if "active_hours" in s or "buckets" in s:
            return [{"active_hours": self.active_hours}]
        if "SnapshotAt" in s and "errors" in s.lower():
            return [self.health_row]
        if "Verdict" in s and params:
            url = params[0]
            v = self.verdicts.get(url)
            return [{"Verdict": v}] if v is not None else [{"Verdict": None}]
        if "sk.Keyword" in s and params:
            url = params[0]
            kws = self.keywords_map.get(url, [])
            return [{"Keyword": k, "Polarity": p} for k, p in kws]
        if "active_hours" in s.lower():
            return [{"active_hours": self.active_hours}]
        return []

    def log(self, level, message, source=None, context=None):
        self.logs.append((level, message, source))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def scripted_db():
    return ScriptedDB(
        new_entrants=[
            {
                "ProductID": 100,
                "ProductName": "린넨 반팔 원피스",
                "ProductURL": "https://a-bly.com/p/100",
                "AblyPrice": 39000,
                "ImageURL": "https://img/100.jpg",
                "BestRank": 1,
                "CreatedAt": datetime.now(timezone.utc),
            },
            {
                "ProductID": 101,
                "ProductName": "겨울 패딩 코트",
                "ProductURL": "https://a-bly.com/p/101",
                "AblyPrice": 89000,
                "ImageURL": None,
                "BestRank": 8,
                "CreatedAt": datetime.now(timezone.utc),
            },
        ],
        big_moves=[
            {
                "ProductID": 200,
                "ProductName": "베스트 상품",
                "ProductURL": "https://a-bly.com/p/200",
                "Price": 29000,
                "ImageURL": None,
                "PrevPos": 45,
                "CurrPos": 7,
                "Delta": 38,
            },
        ],
        seasonal={"IncCount": 12, "ExcCount": 3, "Neutral": 35, "Total": 50},
        health={"snapshots": 240, "distinct_products": 80,
                "errors": 2, "last_age_min": 65},
        verdicts={
            "https://a-bly.com/p/100": "Include",
            "https://a-bly.com/p/101": "Exclude",
            "https://a-bly.com/p/200": "Include",
        },
        keywords={
            "https://a-bly.com/p/100": [("린넨", "Include"), ("반팔", "Include"), ("원피스", "Include")],
            "https://a-bly.com/p/101": [("겨울", "Exclude"), ("패딩", "Exclude")],
        },
        active_hours=22,
    )


# ---------------------------------------------------------------------------
# Collect()
# ---------------------------------------------------------------------------
class TestCollect:
    def test_collect_returns_report(self, scripted_db):
        agent = MorningBrief(db=scripted_db, top_n=5)
        report = agent.collect()

        assert isinstance(report, BriefReport)
        assert len(report.new_entrants) == 2
        assert len(report.big_moves) == 1
        assert report.seasonal is not None
        assert report.seasonal.include_count == 12
        assert report.seasonal.exclude_count == 3
        assert report.health is not None
        assert report.health.snapshots_24h == 240
        assert report.health.errors_24h == 2

    def test_new_entrant_shape(self, scripted_db):
        agent = MorningBrief(db=scripted_db, top_n=5)
        report = agent.collect()
        e = report.new_entrants[0]
        assert isinstance(e, NewEntrant)
        assert e.product_name == "린넨 반팔 원피스"
        assert e.best_rank == 1
        assert e.price == 39000
        assert e.seasonal_verdict == "Include"
        assert "린넨(I)" in e.seasonal_keywords

    def test_big_move_shape(self, scripted_db):
        agent = MorningBrief(db=scripted_db, top_n=5)
        report = agent.collect()
        m = report.big_moves[0]
        assert isinstance(m, BigMove)
        assert m.previous_rank == 45
        assert m.current_rank == 7
        assert m.delta == 38

    def test_empty_report(self):
        db = ScriptedDB()
        agent = MorningBrief(db=db)
        report = agent.collect()
        assert report.new_entrants == []
        assert report.big_moves == []
        assert report.has_content is False

    def test_seasonal_disabled_when_zero_total(self):
        """Seasonal row with total=0 should yield None."""
        db = ScriptedDB(
            seasonal={"IncCount": 0, "ExcCount": 0, "Neutral": 0, "Total": 0},
        )
        agent = MorningBrief(db=db)
        report = agent.collect()
        assert report.seasonal is None


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
class TestRendering:
    def test_html_contains_key_elements(self, scripted_db):
        agent = MorningBrief(db=scripted_db)
        report = agent.collect()
        html = render_html(report)

        # Header
        assert "VerCom" in html and "Morning Brief" in html

        # Metrics
        assert "New entrants" in html
        assert "Big moves" in html
        assert "In-season" in html

        # Product names rendered
        assert "린넨 반팔 원피스" in html
        assert "베스트 상품" in html

        # Safe HTML (no script/iframe)
        assert "<script" not in html.lower()
        assert "<iframe" not in html.lower()

    def test_html_escapes_special_chars(self):
        db = ScriptedDB(
            new_entrants=[{
                "ProductID": 1,
                "ProductName": "<script>evil</script> & 'quote'",
                "ProductURL": "https://x/1",
                "AblyPrice": 100,
                "ImageURL": None,
                "BestRank": 1,
                "CreatedAt": datetime.now(timezone.utc),
            }],
        )
        agent = MorningBrief(db=db)
        report = agent.collect()
        html = render_html(report)
        assert "<script>evil</script>" not in html
        assert "&lt;script&gt;evil&lt;/script&gt;" in html

    def test_plaintext_readable(self, scripted_db):
        agent = MorningBrief(db=scripted_db)
        report = agent.collect()
        text = render_plaintext(report)
        assert "NEW ENTRANTS" in text
        assert "BIG MOVES" in text
        assert "린넨 반팔 원피스" in text
        # Big-move direction indicator (up arrow character ↑)
        assert "↑" in text or "+38" in text

    def test_html_when_no_content(self):
        db = ScriptedDB()
        agent = MorningBrief(db=db)
        report = agent.collect()
        html = render_html(report)
        assert "No new entrants" in html or "No big moves" in html


# ---------------------------------------------------------------------------
# run() — email logic
# ---------------------------------------------------------------------------
class TestRunBehavior:
    def test_dry_run_does_not_send(self, scripted_db, monkeypatch):
        sent = []
        monkeypatch.setattr(
            "src.agents.morning_brief.send_email",
            lambda **kw: sent.append(kw) or True,
        )

        agent = MorningBrief(db=scripted_db)
        agent.run(dry_run=True)

        assert sent == []

    def test_sends_email_when_content(self, scripted_db, monkeypatch):
        sent = []
        monkeypatch.setattr(
            "src.agents.morning_brief.send_email",
            lambda **kw: sent.append(kw) or True,
        )

        agent = MorningBrief(db=scripted_db)
        agent.run()

        assert len(sent) == 1
        assert "VerCom" in sent[0]["subject"]
        assert sent[0]["html"] is not None
        assert sent[0]["body"] is not None

    def test_no_email_when_no_content(self, monkeypatch):
        sent = []
        monkeypatch.setattr(
            "src.agents.morning_brief.send_email",
            lambda **kw: sent.append(kw) or True,
        )
        db = ScriptedDB()
        agent = MorningBrief(db=db)
        agent.run()
        assert sent == []

    def test_save_html_to_file(self, scripted_db, tmp_path):
        out = tmp_path / "preview.html"
        agent = MorningBrief(db=scripted_db)
        agent.run(dry_run=True, save_html_to=str(out))
        assert out.exists()
        content = out.read_text(encoding="utf-8")
        assert "Morning Brief" in content


# ---------------------------------------------------------------------------
# Subject line
# ---------------------------------------------------------------------------
class TestSubject:
    def test_subject_includes_counts(self, scripted_db):
        agent = MorningBrief(db=scripted_db)
        report = agent.collect()
        subj = agent._subject(report)
        assert "2 new" in subj
        assert "1 moves" in subj
        assert "12 in-season" in subj

    def test_subject_no_seasonal(self, monkeypatch):
        db = ScriptedDB(
            new_entrants=[{
                "ProductID": 1, "ProductName": "test", "ProductURL": "https://x/1",
                "AblyPrice": 100, "ImageURL": None, "BestRank": 1,
                "CreatedAt": datetime.now(timezone.utc),
            }],
            seasonal=None,
        )
        agent = MorningBrief(db=db)
        report = agent.collect()
        subj = agent._subject(report)
        assert "in-season" not in subj
