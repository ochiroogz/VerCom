"""scout_health.py — Cloudflare block detection + cooldown for AblyKeywordScout.

Win Task Scheduler-аас 4 цаг тутамд `ably_keyword_scout` дуудагдана.
Cloudflare Turnstile-аас challenge гарвал scrape бүх keyword-д unsub
буцаах болохоор bot detection erstand өндөр болж браузерийн нэр хүнд
доройтоно. Тиймээс:

1. Scout fail хийсэн (cloudflare suspected) бол `mark_cloudflare_block()`-ээр
   `SystemLogs`-д **CRITICAL** entry бичнэ.
2. Дараагийн scheduled run эхлэхдээ `cooldown_active()` шалгаж — сүүлийн N
   цагт ийм CRITICAL entry байгаа бол run-ыг **skip** хийж exit code 0
   буцаана. (Win TS retry-ээс сэргийлэхийн тулд.)
3. Cooldown дуусахад автоматаар үргэлжилнэ. Cooldown-ыг бариагүй scheduler
   loop-аас зайлсхийсэн simple state machine.

`ABLY_BLOCK_COOLDOWN_HOURS` (.env, default 6 цаг)-аар хугацаа удирдана.
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

from loguru import logger

# SystemLogs entry distinguisher — энэ exact substring-аар cooldown query хийнэ
BLOCK_MARKER = "cloudflare_blocked"
DEFAULT_COOLDOWN_HOURS = 6
SOURCE = "ably_keyword_scout"


# ---------------------------------------------------------------------------
# Heuristics: Cloudflare block detection
# ---------------------------------------------------------------------------
# HTML-аас Cloudflare challenge-ийг таних маркерууд (case-insensitive).
_CLOUDFLARE_HTML_MARKERS = (
    "challenges.cloudflare",
    "just a moment",
    "verify you are human",
    "cf-please-wait",
    "__cf_chl_",
    "turnstile",
)


def looks_like_cloudflare_block(html: Optional[str]) -> bool:
    """HTML body-д Cloudflare challenge маркер байгаа эсэх."""
    if not html:
        return False
    low = html.lower()
    return any(marker in low for marker in _CLOUDFLARE_HTML_MARKERS)


def looks_empty_scout(per_keyword) -> bool:
    """`AblyKeywordScout` result-ийн бүх keyword `fetched=0` бол True.

    Энэ нь Cloudflare block-ийн **зах** signal — search request амжилтгүй
    болсон тул API response-уудыг capture хийсэнгүй. (Шинэ keyword-ууд
    хоосон рultаg буцаавал False — нэг л keyword-д data ирвэл OK гэж
    үзнэ.)
    """
    items = list(per_keyword)
    if not items:
        return True
    return all(getattr(k, "fetched", 0) == 0 for k in items)


# ---------------------------------------------------------------------------
# Cooldown state (read/write via SystemLogs)
# ---------------------------------------------------------------------------
def cooldown_active(db, *, hours: Optional[int] = None) -> Optional[datetime]:
    """Сүүлийн N цагт cloudflare_blocked CRITICAL entry байгаа эсэх.

    Returns:
        Хамгийн сүүлийн block timestamp (datetime) — cooldown идэвхтэй бол.
        None — cooldown идэвхгүй (run үргэлжилнэ).
    """
    h = hours if hours is not None else _env_int(
        "ABLY_BLOCK_COOLDOWN_HOURS", DEFAULT_COOLDOWN_HOURS
    )
    if h <= 0:
        return None
    try:
        row = db.fetch_one(
            f"""
            SELECT TOP 1 [Timestamp]
              FROM SystemLogs
             WHERE Source = ?
               AND Level  = 'CRITICAL'
               AND Message LIKE ?
               AND [Timestamp] >= DATEADD(HOUR, -?, SYSUTCDATETIME())
             ORDER BY [Timestamp] DESC
            """,
            (SOURCE, f"%{BLOCK_MARKER}%", int(h)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("cooldown_active: SystemLogs query failed: {}", exc)
        return None
    if row is None:
        return None
    return row[0]


def mark_cloudflare_block(db, *, detail: str = "") -> None:
    """SystemLogs-д CRITICAL entry бичиж cooldown эхлүүлнэ."""
    msg = f"{BLOCK_MARKER}: {detail}".strip(": ").strip() if detail else BLOCK_MARKER
    try:
        db.log("CRITICAL", msg, source=SOURCE)
    except Exception as exc:  # noqa: BLE001
        logger.exception("mark_cloudflare_block failed: {}", exc)


def cooldown_remaining_hours(blocked_at: datetime,
                             *, hours: Optional[int] = None) -> float:
    """Cooldown дуусахад хичнээн цаг үлдсэн (approx, UTC)."""
    h = hours if hours is not None else _env_int(
        "ABLY_BLOCK_COOLDOWN_HOURS", DEFAULT_COOLDOWN_HOURS
    )
    from datetime import timezone
    now = datetime.now(timezone.utc)
    if blocked_at.tzinfo is None:
        from datetime import timezone as _tz
        blocked_at = blocked_at.replace(tzinfo=_tz.utc)
    elapsed = (now - blocked_at).total_seconds() / 3600.0
    return max(0.0, h - elapsed)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _env_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid {}={!r} — using default {}", key, raw, default)
        return default
