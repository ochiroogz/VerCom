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

    **Patchright safety**: Patchright-ийн README-ийн дагуу `viewport`,
    `is_mobile`, `has_touch`, `device_scale_factor` зэрэг fingerprint-аас
    тэмдэгт болж болзошгүй параметрүүдийг patchright үед НЭ дамжуулна.
    `no_viewport=True` нь Chrome-ыг бодит дэлгэцийн хэмжээгээр launch хийнэ.
    """
    if use_patchright():
        # Минимум зайлсхийх kwargs — patchright-д тэмдэг өгөхгүй
        return {
            "user_agent": user_agent or HUMAN_USER_AGENT,
            "locale": locale,
            "timezone_id": timezone_id,
            "no_viewport": True,                # ← бодит виндоу size
            "extra_http_headers": {
                "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
            },
        }
    # Стандарт Playwright (patchright OFF) тохиолдолд хуучин mobile emulation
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
    """Chromium флагууд.

    **Patchright safety**: Patchright нь өөрөө `--disable-blink-features=
    AutomationControlled` зэрэг бүх stealth flag-уудыг тохируулдаг. Гадуурх
    нэмэлт args нь patchright-ийг **детекцлэгдэх** боломжтой болгоно.
    Тиймээс patchright үед хоосон list буцаана.
    """
    if use_patchright():
        return []
    return [
        "--disable-blink-features=AutomationControlled",
        "--no-default-browser-check",
        "--no-first-run",
        "--disable-popup-blocking",
        "--disable-features=IsolateOrigins,site-per-process",
    ]


def chromium_channel() -> str | None:
    """Patchright-д бодит Chrome ашиглах.

    `channel='chrome'` нь танай суулгасан Chrome-ыг (Chromium биш) launch
    хийнэ. Cloudflare Turnstile-д хамгийн өндөр амжилт өгдөг.
    `.env`-ийн `PLAYWRIGHT_CHANNEL` (default 'chrome' patchright үед)-аар
    overlap.
    """
    if not use_patchright():
        return None
    return os.getenv("PLAYWRIGHT_CHANNEL", "chrome").strip() or None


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
