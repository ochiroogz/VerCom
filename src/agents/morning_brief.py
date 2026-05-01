"""morning_brief.py — MorningBrief Agent.

Өглөө бүрийн 08:00 дуудагдах агент:

1. Өмнөх 24 цагт TrendHunter-ээс цуглуулсан **шинэ entrants** + **big moves** (top 10 each)
2. Seasonal breakdown (in / out / neutral)
3. Category × ranking distribution
4. System health (scan count, error count, last scan age)
5. HTML email (inline CSS) + plaintext fallback илгээнэ

CLI:
    python -m src.agents.morning_brief                        # Илгээх
    python -m src.agents.morning_brief --dry-run              # Preview only
    python -m src.agents.morning_brief --dry-run --save preview.html
    python -m src.agents.morning_brief --since-hours 48       # Өөр window
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

from src.db import get_db
from src.tools.integrations import send_email

load_dotenv()

SOURCE_NAME = "MorningBrief"
DEFAULT_WINDOW_HOURS = 24
DEFAULT_TOP_N = 10


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class NewEntrant:
    product_id: int
    product_name: str
    product_url: str
    best_rank: int
    price: Optional[int]
    image_url: Optional[str]
    first_seen: datetime
    seasonal_verdict: Optional[str]      # 'Include' | 'Exclude' | None
    seasonal_keywords: list[str]


@dataclass(slots=True)
class BigMove:
    product_id: int
    product_name: str
    product_url: str
    previous_rank: int
    current_rank: int
    delta: int                           # positive = climbed
    price: Optional[int]
    image_url: Optional[str]
    seasonal_verdict: Optional[str]


@dataclass(slots=True)
class SeasonalBreakdown:
    season: str
    include_count: int
    exclude_count: int
    neutral_count: int
    total_scanned: int


@dataclass(slots=True)
class SystemHealth:
    snapshots_24h: int
    distinct_products_24h: int
    errors_24h: int
    last_scan_age_min: Optional[int]
    hourly_success_rate: float           # 0..1 — fraction of hours with ≥1 snapshot


@dataclass(slots=True)
class BriefReport:
    generated_at: datetime
    window_hours: int
    new_entrants: list[NewEntrant] = field(default_factory=list)
    big_moves: list[BigMove] = field(default_factory=list)
    seasonal: Optional[SeasonalBreakdown] = None
    health: Optional[SystemHealth] = None

    @property
    def has_content(self) -> bool:
        return bool(self.new_entrants or self.big_moves)

    def summary_line(self) -> str:
        parts = [
            f"{len(self.new_entrants)} new",
            f"{len(self.big_moves)} movers",
        ]
        if self.seasonal:
            parts.append(
                f"{self.seasonal.include_count} in-season / "
                f"{self.seasonal.exclude_count} out"
            )
        return ", ".join(parts)


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
class MorningBrief:
    """Daily digest agent — хийж байгаа зүйлийнхээ товч."""

    def __init__(
        self,
        *,
        db=None,
        window_hours: int = DEFAULT_WINDOW_HOURS,
        top_n: int = DEFAULT_TOP_N,
        big_move_threshold: int = 10,
    ) -> None:
        self.db = db or get_db()
        self.window_hours = window_hours
        self.top_n = top_n
        self.big_move_threshold = big_move_threshold

    # ------------------------------------------------------------------ #
    # Public entry points
    # ------------------------------------------------------------------ #
    def collect(self) -> BriefReport:
        """Цуглуулж report-ыг буцаана (email илгээхгүй)."""
        now = datetime.now(timezone.utc)
        report = BriefReport(
            generated_at=now,
            window_hours=self.window_hours,
            new_entrants=self._fetch_new_entrants(),
            big_moves=self._fetch_big_moves(),
            seasonal=self._fetch_seasonal_breakdown(),
            health=self._fetch_system_health(),
        )
        return report

    def run(self, *, dry_run: bool = False,
            save_html_to: Optional[str] = None) -> BriefReport:
        """Collect + render + (optionally) send email."""
        report = self.collect()
        html = render_html(report)
        plaintext = render_plaintext(report)

        if save_html_to:
            with open(save_html_to, "w", encoding="utf-8") as f:
                f.write(html)
            logger.info("HTML preview хадгалав: {}", save_html_to)

        summary = report.summary_line()
        logger.info("MorningBrief: {}", summary)

        if dry_run:
            logger.info("[DRY-RUN] Email илгээхгүй. Summary=%s", summary)
            return report

        if not report.has_content:
            logger.info("Энэ хугацаанд activity байхгүй — email илгээхгүй.")
            return report

        subject = self._subject(report)
        sent = send_email(subject=subject, body=plaintext, html=html)
        if sent:
            self.db.log("INFO", f"Morning brief sent: {summary}",
                        source=SOURCE_NAME)
        else:
            self.db.log("WARNING",
                        f"Morning brief send failed (email misconfigured?): {summary}",
                        source=SOURCE_NAME)
        return report

    def _subject(self, report: BriefReport) -> str:
        date_str = report.generated_at.strftime("%Y-%m-%d")
        inseason_hint = ""
        if report.seasonal:
            inseason_hint = f" · {report.seasonal.include_count} in-season"
        return (
            f"[VerCom] {date_str} · "
            f"{len(report.new_entrants)} new · "
            f"{len(report.big_moves)} moves{inseason_hint}"
        )

    # ------------------------------------------------------------------ #
    # Queries
    # ------------------------------------------------------------------ #
    def _fetch_new_entrants(self) -> list[NewEntrant]:
        """Сүүлийн window-т анх удаа харагдсан product-уудаас top_n highlight."""
        rows = self.db.query_dict(
            f"""
            WITH candidates AS (
                SELECT p.ProductID,
                       p.ProductName,
                       p.SourceURL AS ProductURL,
                       p.AblyPrice,
                       p.CreatedAt,
                       (SELECT MIN(rs.Position)
                          FROM RankingSnapshots rs
                         WHERE rs.ProductURL = p.SourceURL
                           AND rs.SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
                       ) AS BestRank,
                       (SELECT TOP 1 rs.ImageURL
                          FROM RankingSnapshots rs
                         WHERE rs.ProductURL = p.SourceURL
                         ORDER BY rs.SnapshotID DESC
                       ) AS ImageURL
                  FROM Products p
                 WHERE p.CreatedAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
            )
            SELECT TOP {int(self.top_n)} *
              FROM candidates
             WHERE BestRank IS NOT NULL
             ORDER BY BestRank ASC, CreatedAt DESC
            """
        )
        return [
            NewEntrant(
                product_id=int(r["ProductID"]),
                product_name=r["ProductName"] or "",
                product_url=r["ProductURL"],
                best_rank=int(r["BestRank"]),
                price=_as_int(r.get("AblyPrice")),
                image_url=r.get("ImageURL"),
                first_seen=r["CreatedAt"],
                seasonal_verdict=self._verdict_for(r["ProductURL"]),
                seasonal_keywords=self._keywords_for(r["ProductURL"]),
            )
            for r in rows
        ]

    def _fetch_big_moves(self) -> list[BigMove]:
        """
        Сүүлийн window-ийн **сүүлийн** position - **эхлэлийн** position >= threshold.

        Өөр үгээр хэлэхэд: 24 цаг өмнөхтэй өнөөдрийн delta. Эерэг дельт бол rank up.
        """
        rows = self.db.query_dict(
            f"""
            WITH windowed AS (
                SELECT rs.ProductURL,
                       rs.Position,
                       rs.SnapshotAt,
                       rs.ProductName,
                       rs.Price,
                       rs.ImageURL,
                       ROW_NUMBER() OVER (PARTITION BY rs.ProductURL ORDER BY rs.SnapshotAt DESC) AS rn_desc,
                       ROW_NUMBER() OVER (PARTITION BY rs.ProductURL ORDER BY rs.SnapshotAt ASC)  AS rn_asc
                  FROM RankingSnapshots rs
                 WHERE rs.Platform = 'ably'
                   AND rs.SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
            ),
            pairs AS (
                SELECT w1.ProductURL,
                       w1.Position AS CurrPos,
                       w2.Position AS PrevPos,
                       w1.SnapshotAt AS CurrAt,
                       w2.SnapshotAt AS PrevAt,
                       w1.ProductName,
                       w1.Price,
                       w1.ImageURL
                  FROM windowed w1
                  JOIN windowed w2 ON w1.ProductURL = w2.ProductURL
                 WHERE w1.rn_desc = 1 AND w2.rn_asc = 1
                   AND w1.SnapshotAt > w2.SnapshotAt
            )
            SELECT TOP {int(self.top_n)} p.ProductID,
                   pairs.ProductURL,
                   pairs.ProductName,
                   pairs.Price,
                   pairs.ImageURL,
                   pairs.PrevPos,
                   pairs.CurrPos,
                   (pairs.PrevPos - pairs.CurrPos) AS Delta
              FROM pairs
              LEFT JOIN Products p ON p.SourceURL = pairs.ProductURL
             WHERE ABS(pairs.PrevPos - pairs.CurrPos) >= {int(self.big_move_threshold)}
             ORDER BY ABS(pairs.PrevPos - pairs.CurrPos) DESC
            """
        )
        return [
            BigMove(
                product_id=int(r["ProductID"]) if r.get("ProductID") is not None else 0,
                product_name=r.get("ProductName") or "",
                product_url=r["ProductURL"],
                previous_rank=int(r["PrevPos"]),
                current_rank=int(r["CurrPos"]),
                delta=int(r["Delta"]),
                price=_as_int(r.get("Price")),
                image_url=r.get("ImageURL"),
                seasonal_verdict=self._verdict_for(r["ProductURL"]),
            )
            for r in rows
        ]

    def _fetch_seasonal_breakdown(self) -> Optional[SeasonalBreakdown]:
        """Window дотор scan хийгдсэн бүх product-г in/out/neutral-аар хуваана."""
        try:
            rows = self.db.query_dict(
                f"""
                WITH scanned AS (
                    SELECT DISTINCT rs.ProductURL
                      FROM RankingSnapshots rs
                     WHERE rs.SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
                       AND rs.Platform = 'ably'
                )
                SELECT
                  SUM(CASE WHEN EXISTS (
                      SELECT 1 FROM ProductSeasonalTags pst
                       WHERE pst.ProductURL = s.ProductURL AND pst.Polarity='Include'
                  ) AND NOT EXISTS (
                      SELECT 1 FROM ProductSeasonalTags pst
                       WHERE pst.ProductURL = s.ProductURL AND pst.Polarity='Exclude'
                  ) THEN 1 ELSE 0 END) AS IncCount,
                  SUM(CASE WHEN EXISTS (
                      SELECT 1 FROM ProductSeasonalTags pst
                       WHERE pst.ProductURL = s.ProductURL AND pst.Polarity='Exclude'
                  ) AND NOT EXISTS (
                      SELECT 1 FROM ProductSeasonalTags pst
                       WHERE pst.ProductURL = s.ProductURL AND pst.Polarity='Include'
                  ) THEN 1 ELSE 0 END) AS ExcCount,
                  SUM(CASE WHEN NOT EXISTS (
                      SELECT 1 FROM ProductSeasonalTags pst
                       WHERE pst.ProductURL = s.ProductURL
                  ) THEN 1 ELSE 0 END) AS Neutral,
                  COUNT(*) AS Total
                  FROM scanned s
                """
            )
            if not rows:
                return None
            r = rows[0]
            total = int(r["Total"] or 0)
            if total == 0:
                return None

            season = self._current_season()
            return SeasonalBreakdown(
                season=season,
                include_count=int(r["IncCount"] or 0),
                exclude_count=int(r["ExcCount"] or 0),
                neutral_count=int(r["Neutral"] or 0),
                total_scanned=total,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Seasonal breakdown unavailable (likely no migration yet): {}", exc)
            return None

    def _fetch_system_health(self) -> SystemHealth:
        h = self.db.query_dict(
            f"""
            SELECT
              (SELECT COUNT(*) FROM RankingSnapshots
                WHERE SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
              ) AS snapshots,
              (SELECT COUNT(DISTINCT ProductURL) FROM RankingSnapshots
                WHERE SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
              ) AS distinct_products,
              (SELECT COUNT(*) FROM SystemLogs
                WHERE Level IN ('ERROR','CRITICAL')
                  AND [Timestamp] >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
              ) AS errors,
              (SELECT DATEDIFF(MINUTE, MAX(SnapshotAt), SYSUTCDATETIME())
                 FROM RankingSnapshots
              ) AS last_age_min
            """
        )[0]

        # Distinct hour-buckets via derived table (SQL Server disallows
        # COUNT(DISTINCT expression)-н арифметик хамт).
        try:
            hourly = self.db.query_dict(
                f"""
                SELECT COUNT(*) AS active_hours
                  FROM (
                    SELECT DISTINCT
                           CAST(SnapshotAt AS DATE) AS d,
                           DATEPART(HOUR, SnapshotAt) AS h
                      FROM RankingSnapshots
                     WHERE SnapshotAt >= DATEADD(HOUR, -{int(self.window_hours)}, SYSUTCDATETIME())
                  ) AS buckets
                """
            )[0]
            active_hours = int(hourly["active_hours"] or 0)
        except Exception as exc:  # noqa: BLE001
            logger.debug("active_hours query failed: {}", exc)
            active_hours = 0
        expected = max(self.window_hours, 1)
        success_rate = min(1.0, float(active_hours) / expected)

        return SystemHealth(
            snapshots_24h=int(h["snapshots"] or 0),
            distinct_products_24h=int(h["distinct_products"] or 0),
            errors_24h=int(h["errors"] or 0),
            last_scan_age_min=(
                int(h["last_age_min"]) if h["last_age_min"] is not None else None
            ),
            hourly_success_rate=success_rate,
        )

    def _verdict_for(self, product_url: str) -> Optional[str]:
        try:
            rows = self.db.query_dict(
                """
                SELECT TOP 1
                  CASE WHEN has_inc = 1 AND has_exc = 1 THEN 'Ambiguous'
                       WHEN has_inc = 1 THEN 'Include'
                       WHEN has_exc = 1 THEN 'Exclude'
                       ELSE NULL END AS Verdict
                FROM (
                  SELECT
                    MAX(CASE WHEN Polarity='Include' THEN 1 ELSE 0 END) AS has_inc,
                    MAX(CASE WHEN Polarity='Exclude' THEN 1 ELSE 0 END) AS has_exc
                  FROM ProductSeasonalTags
                  WHERE ProductURL = ?
                ) t
                """,
                (product_url,),
            )
            return rows[0]["Verdict"] if rows else None
        except Exception:  # noqa: BLE001
            return None

    def _keywords_for(self, product_url: str, limit: int = 5) -> list[str]:
        try:
            rows = self.db.query_dict(
                f"""
                SELECT TOP {int(limit)} sk.Keyword, pst.Polarity
                  FROM ProductSeasonalTags pst
                  JOIN SeasonalKeywords sk ON sk.KeywordID = pst.KeywordID
                 WHERE pst.ProductURL = ?
                 ORDER BY pst.Polarity, sk.Priority
                """,
                (product_url,),
            )
            return [f"{r['Keyword']}({r['Polarity'][0]})" for r in rows]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _current_season() -> str:
        from src.knowledge.seasonal import get_current_season
        return get_current_season()


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def render_html(report: BriefReport) -> str:
    """Email-safe HTML (inline styles, no external resources)."""
    return _HTML_TEMPLATE.format(
        title=_subject_title(report),
        generated_at=report.generated_at.astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        window_hours=report.window_hours,
        summary_card=_render_summary_card(report),
        seasonal_card=_render_seasonal_card(report.seasonal),
        health_card=_render_health_card(report.health),
        new_entrants=_render_new_entrants(report.new_entrants),
        big_moves=_render_big_moves(report.big_moves),
    )


def render_plaintext(report: BriefReport) -> str:
    lines = [
        "VerCom Morning Brief",
        f"Generated: {report.generated_at.isoformat()} ({report.window_hours}h window)",
        "",
        report.summary_line(),
    ]
    if report.seasonal:
        s = report.seasonal
        lines.append(
            f"Seasonal: {s.season} — in={s.include_count} out={s.exclude_count} "
            f"neutral={s.neutral_count} (of {s.total_scanned})"
        )
    if report.health:
        h = report.health
        lines.append(
            f"Health: {h.snapshots_24h} snapshots / {h.distinct_products_24h} products / "
            f"{h.errors_24h} errors / uptime={h.hourly_success_rate:.0%}"
        )
    lines.append("")

    if report.new_entrants:
        lines.append(f"=== NEW ENTRANTS ({len(report.new_entrants)}) ===")
        for e in report.new_entrants:
            badge = _seasonal_badge_plain(e.seasonal_verdict)
            lines.append(
                f"  #{e.best_rank:<3} [{badge}] {(e.product_name or '')[:60]}  "
                f"{_fmt_price(e.price)}  {e.product_url}"
            )
    if report.big_moves:
        lines.append("")
        lines.append(f"=== BIG MOVES ({len(report.big_moves)}) ===")
        for m in report.big_moves:
            direction = "↑" if m.delta > 0 else "↓"
            badge = _seasonal_badge_plain(m.seasonal_verdict)
            lines.append(
                f"  {direction} {m.previous_rank:<3} -> {m.current_rank:<3} "
                f"({m.delta:+d}) [{badge}] {(m.product_name or '')[:60]}"
            )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# HTML template helpers (inline CSS only, email-client safe)
# ---------------------------------------------------------------------------
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="mn">
<head>
<meta charset="UTF-8">
<title>{title}</title>
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Malgun Gothic',sans-serif;margin:0;padding:20px;background:#f5f6f8;color:#222;">
<div style="max-width:720px;margin:0 auto;background:#fff;border-radius:10px;box-shadow:0 1px 4px rgba(0,0,0,.08);overflow:hidden;">

<div style="background:linear-gradient(135deg,#4c6ef5,#845ef7);padding:24px;color:#fff;">
  <div style="font-size:20px;font-weight:700;">VerCom · Morning Brief</div>
  <div style="opacity:.85;margin-top:4px;font-size:13px;">{generated_at} · last {window_hours}h</div>
</div>

<div style="padding:20px;">

{summary_card}

{seasonal_card}

{health_card}

{new_entrants}

{big_moves}

<div style="text-align:center;color:#aaa;font-size:11px;padding:14px 0 0;border-top:1px solid #eee;margin-top:14px;">
  VerCom automation · sent by MorningBrief agent
</div>
</div></div></body></html>"""


def _render_summary_card(report: BriefReport) -> str:
    return (
        '<div style="display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap;">'
        f'{_metric_box("New entrants", len(report.new_entrants), "#4c6ef5")}'
        f'{_metric_box("Big moves", len(report.big_moves), "#f76707")}'
        f'{_metric_box("In-season", report.seasonal.include_count if report.seasonal else "-", "#37b24d")}'
        f'{_metric_box("Out-of-season", report.seasonal.exclude_count if report.seasonal else "-", "#868e96")}'
        '</div>'
    )


def _metric_box(label: str, value, color: str) -> str:
    return (
        '<div style="flex:1;min-width:130px;padding:14px;border:1px solid #eee;'
        'border-radius:8px;background:#fafbfc;text-align:center;">'
        f'<div style="font-size:26px;font-weight:700;color:{color};">{value}</div>'
        f'<div style="font-size:12px;color:#666;margin-top:4px;">{label}</div>'
        '</div>'
    )


def _render_seasonal_card(seasonal: Optional[SeasonalBreakdown]) -> str:
    if seasonal is None or seasonal.total_scanned == 0:
        return ""
    inc_pct = seasonal.include_count / seasonal.total_scanned * 100
    exc_pct = seasonal.exclude_count / seasonal.total_scanned * 100
    neu_pct = seasonal.neutral_count / seasonal.total_scanned * 100
    return (
        '<div style="background:#f8f9fa;border-radius:8px;padding:14px;margin-bottom:16px;">'
        f'<div style="font-size:13px;color:#555;margin-bottom:6px;">Seasonal signal ({seasonal.season})</div>'
        '<div style="display:flex;height:20px;border-radius:4px;overflow:hidden;background:#e9ecef;">'
        f'<div style="width:{inc_pct:.1f}%;background:#37b24d;" title="In-season"></div>'
        f'<div style="width:{neu_pct:.1f}%;background:#adb5bd;" title="Neutral"></div>'
        f'<div style="width:{exc_pct:.1f}%;background:#fa5252;" title="Out-of-season"></div>'
        '</div>'
        '<div style="display:flex;gap:12px;margin-top:8px;font-size:11px;color:#666;">'
        f'<span>🟢 In-season: {seasonal.include_count}</span>'
        f'<span>⚪ Neutral: {seasonal.neutral_count}</span>'
        f'<span>🔴 Out-of-season: {seasonal.exclude_count}</span>'
        f'<span style="margin-left:auto;">Total scanned: {seasonal.total_scanned}</span>'
        '</div>'
        '</div>'
    )


def _render_health_card(h: Optional[SystemHealth]) -> str:
    if h is None:
        return ""
    uptime_color = (
        "#37b24d" if h.hourly_success_rate >= 0.8
        else "#fab005" if h.hourly_success_rate >= 0.5 else "#fa5252"
    )
    err_color = "#fa5252" if h.errors_24h > 0 else "#868e96"
    last_age = (
        f"{h.last_scan_age_min} min ago" if h.last_scan_age_min is not None
        else "never"
    )
    age_color = (
        "#37b24d" if h.last_scan_age_min is not None and h.last_scan_age_min < 90
        else "#fab005" if h.last_scan_age_min is not None and h.last_scan_age_min < 180
        else "#fa5252"
    )
    return (
        '<div style="background:#f8f9fa;border-radius:8px;padding:14px;margin-bottom:16px;font-size:12px;color:#555;">'
        '<div style="font-size:13px;margin-bottom:6px;">System health</div>'
        '<div style="display:flex;gap:16px;flex-wrap:wrap;">'
        f'<span>📊 {h.snapshots_24h} snapshots</span>'
        f'<span>🏷️ {h.distinct_products_24h} products</span>'
        f'<span style="color:{uptime_color};">⏱️ uptime {h.hourly_success_rate:.0%}</span>'
        f'<span style="color:{err_color};">⚠️ {h.errors_24h} errors</span>'
        f'<span style="color:{age_color};">🕐 last scan: {last_age}</span>'
        '</div></div>'
    )


def _render_new_entrants(entries: list[NewEntrant]) -> str:
    if not entries:
        return '<div style="color:#888;font-size:13px;margin-bottom:16px;">No new entrants in this window.</div>'
    rows = []
    for e in entries:
        rows.append(
            '<tr>'
            f'<td style="padding:8px 6px;font-weight:700;color:#4c6ef5;width:40px;">#{e.best_rank}</td>'
            f'<td style="padding:8px 6px;">'
            f'<div style="font-size:13px;line-height:1.35;">{_esc(e.product_name)[:90]}</div>'
            f'<div style="font-size:11px;color:#888;margin-top:2px;">{_seasonal_badge_html(e.seasonal_verdict, e.seasonal_keywords)} &nbsp;·&nbsp; <a href="{_esc(e.product_url)}" style="color:#495057;">open</a></div>'
            f'</td>'
            f'<td style="padding:8px 6px;text-align:right;white-space:nowrap;color:#495057;font-size:12px;">{_fmt_price(e.price)}</td>'
            '</tr>'
        )
    return (
        '<div style="margin-bottom:18px;">'
        f'<h3 style="font-size:15px;color:#333;margin:0 0 10px;">🆕 New entrants · {len(entries)}</h3>'
        '<table style="width:100%;border-collapse:collapse;border:1px solid #eee;border-radius:6px;overflow:hidden;">'
        + "".join(rows) +
        '</table></div>'
    )


def _render_big_moves(moves: list[BigMove]) -> str:
    if not moves:
        return '<div style="color:#888;font-size:13px;">No big moves (≥10 position delta) in this window.</div>'
    rows = []
    for m in moves:
        arrow = "▲" if m.delta > 0 else "▼"
        color = "#37b24d" if m.delta > 0 else "#fa5252"
        rows.append(
            '<tr>'
            f'<td style="padding:8px 6px;width:90px;color:{color};font-weight:700;">'
            f'{arrow} {m.previous_rank} → {m.current_rank}'
            f'<div style="font-size:10px;color:#888;">{m.delta:+d}</div>'
            f'</td>'
            f'<td style="padding:8px 6px;">'
            f'<div style="font-size:13px;line-height:1.35;">{_esc(m.product_name)[:90]}</div>'
            f'<div style="font-size:11px;color:#888;margin-top:2px;">{_seasonal_badge_html(m.seasonal_verdict, [])} &nbsp;·&nbsp; <a href="{_esc(m.product_url)}" style="color:#495057;">open</a></div>'
            f'</td>'
            f'<td style="padding:8px 6px;text-align:right;white-space:nowrap;color:#495057;font-size:12px;">{_fmt_price(m.price)}</td>'
            '</tr>'
        )
    return (
        '<div style="margin-bottom:18px;">'
        f'<h3 style="font-size:15px;color:#333;margin:0 0 10px;">📈 Big moves · {len(moves)}</h3>'
        '<table style="width:100%;border-collapse:collapse;border:1px solid #eee;border-radius:6px;overflow:hidden;">'
        + "".join(rows) +
        '</table></div>'
    )


def _seasonal_badge_html(verdict: Optional[str], keywords: list[str]) -> str:
    if not verdict:
        return '<span style="color:#adb5bd;">—</span>'
    color = {"Include": "#37b24d", "Exclude": "#fa5252", "Ambiguous": "#fab005"}.get(verdict, "#868e96")
    tail = f" ({', '.join(keywords[:3])})" if keywords else ""
    return (
        f'<span style="display:inline-block;padding:1px 6px;background:{color};'
        f'color:#fff;border-radius:3px;font-size:10px;">{verdict[:2].upper()}</span>'
        f'<span style="color:#868e96;">{tail}</span>'
    )


def _seasonal_badge_plain(verdict: Optional[str]) -> str:
    return {"Include": "IN", "Exclude": "OUT", "Ambiguous": "AMB"}.get(verdict or "", "--")


def _subject_title(report: BriefReport) -> str:
    return f"VerCom Morning Brief · {report.generated_at.strftime('%Y-%m-%d')}"


def _esc(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _fmt_price(price: Optional[int]) -> str:
    return f"₩{price:,}" if price else "-"


def _as_int(v) -> Optional[int]:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":  # pragma: no cover
    import argparse
    from src.utils.logging import configure_logging

    configure_logging()

    parser = argparse.ArgumentParser(description="Morning Brief agent")
    parser.add_argument("--window-hours", type=int, default=DEFAULT_WINDOW_HOURS)
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N)
    parser.add_argument("--dry-run", action="store_true",
                        help="Email илгээхгүй — preview only")
    parser.add_argument("--save", type=str, default=None,
                        help="HTML-г файлд хадгалах (жишээ: preview.html)")
    args = parser.parse_args()

    agent = MorningBrief(window_hours=args.window_hours, top_n=args.top_n)
    report = agent.run(dry_run=args.dry_run, save_html_to=args.save)
    print("\n" + render_plaintext(report))
