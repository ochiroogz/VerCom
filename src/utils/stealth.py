"""stealth.py — Korean platform-уудад тохирсон Playwright stealth тохиргоо.

Patchright нь үндсэн `playwright.async_api`-тэй adi interface-тэй боловч
`launch_persistent_context()`-ийг анхдагч anti-detection-той эхлүүлдэг.

Энд бид:
* Korean-ийн стандарт User-Agent
* `Accept-Language: ko-KR,ko;q=0.9,en;q=0.8`
* Asia/Seoul timezone, ko-KR locale
* `--disable-blink-features=AutomationControlled` зэрэг flag-ууд
"""
from __future__ import annotations

import os
import random
from typing import Any

KOREAN_LOCALE = "ko-KR"
KOREAN_TIMEZONE = "Asia/Seoul"

# Сүүлийн үеийн mobile Chrome on Android — Ably mobile UI-ыг нэмж дэмждэг.
HUMAN_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 14; SM-S928N) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130.0.0.0 Mobile Safari/537.36"
)


def build_stealth_context_kwargs(
    *,
    mobile: bool = True,
    user_agent: str | None = None,
    locale: str = KOREAN_LOCALE,
    timezone_id: str = KOREAN_TIMEZONE,
) -> dict[str, Any]:
    """`browser.new_context()` ба `launch_persistent_context()`-д дамжуулах
    stealth-friendly kwargs үүсгэнэ.
    """
    viewport = {"width": 412, "height": 915} if mobile else {"width": 1366, "height": 768}
    return {
        "user_agent": user_agent or HUMAN_USER_AGENT,
        "locale": locale,
        "timezone_id": timezone_id,
        "viewport": viewport,
        "device_scale_factor": 3 if mobile else 1,
        "is_mobile": mobile,
        "has_touch": mobile,
        "extra_http_headers": {
            "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
        },
        "color_scheme": "light",
    }


def chromium_launch_args() -> list[str]:
    """Anti-detection-д тус нэмэх Chromium флагууд."""
    return [
        "--disable-blink-features=AutomationControlled",
        "--no-default-browser-check",
        "--no-first-run",
        "--disable-popup-blocking",
        "--disable-features=IsolateOrigins,site-per-process",
    ]


def random_human_delay_ms(min_ms: int = 800, max_ms: int = 2200) -> int:
    """Ногоон хүний reaction time мэт хэлбэлзэлтэй sleep ms буцаана."""
    return random.randint(min_ms, max_ms)


def is_headless() -> bool:
    """`.env`-аас `PLAYWRIGHT_HEADLESS` уншина."""
    return os.getenv("PLAYWRIGHT_HEADLESS", "false").lower() == "true"


def use_patchright() -> bool:
    """`.env`-аас patchright ашиглах эсэхийг тогтооно."""
    return os.getenv("USE_PATCHRIGHT", "true").lower() == "true"


def user_data_dir() -> str:
    """Persistent profile зам."""
    return os.getenv("PLAYWRIGHT_USER_DATA_DIR", "./browser_data")
