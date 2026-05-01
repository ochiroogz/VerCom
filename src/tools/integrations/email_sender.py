"""email_sender.py — Энгийн SMTP-ээр имэйл илгээх модуль.

`emails` сан ашиглаж байна (`pip install emails`). Хэрэв тохиргоо
дутуу буюу `EMAIL_ENABLED=false` бол imeiline илгээхгүй, зүгээр л warn гаргана.

Хэрэглэх жишээ:
    from src.tools.integrations import send_email

    send_email(
        subject="[VerCom ALERT] Captcha detected",
        body="TrendHunter блоклогдлоо. Manual login шаардлагатай.",
    )
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()


@dataclass(slots=True)
class EmailConfig:
    enabled: bool
    smtp_host: str
    smtp_port: int
    username: str
    password: str
    to: str
    from_addr: str

    @classmethod
    def from_env(cls) -> "EmailConfig":
        return cls(
            enabled=os.getenv("EMAIL_ENABLED", "false").lower() == "true",
            smtp_host=os.getenv("EMAIL_SMTP_HOST", "smtp.gmail.com"),
            smtp_port=int(os.getenv("EMAIL_SMTP_PORT", "587")),
            username=os.getenv("EMAIL_USERNAME", ""),
            password=os.getenv("EMAIL_PASSWORD", ""),
            to=os.getenv("EMAIL_TO", ""),
            from_addr=os.getenv("EMAIL_USERNAME", "") or "vercom@example.com",
        )

    def is_valid(self) -> bool:
        return bool(
            self.enabled and self.smtp_host and self.username
            and self.password and self.to
        )


class EmailSender:
    """SMTP-ээр имэйл илгээгч (singleton).

    Хэрэв `emails` модуль суугаагүй бол warn-гаар хариулна.
    """

    def __init__(self, config: Optional[EmailConfig] = None) -> None:
        self.config = config or EmailConfig.from_env()

    def send(self, *, subject: str, body: str, html: Optional[str] = None) -> bool:
        if not self.config.is_valid():
            logger.warning(
                "Email тохиргоо дутуу эсвэл идэвхгүй байна. Subject={!r}", subject
            )
            return False
        try:
            import emails  # type: ignore[import-not-found]
        except ImportError:
            logger.error("`emails` сан суугаагүй. `pip install emails` хийнэ үү.")
            return False

        message = emails.Message(
            subject=subject,
            text=body,
            html=html,
            mail_from=("VerCom AI", self.config.from_addr),
        )
        smtp_opts = {
            "host": self.config.smtp_host,
            "port": self.config.smtp_port,
            "user": self.config.username,
            "password": self.config.password,
            "tls": True,
        }
        try:
            response = message.send(to=self.config.to, smtp=smtp_opts)
            ok = response.status_code in (250, 200)
            if ok:
                logger.info("Email явуулав: {!r} -> {}", subject, self.config.to)
            else:
                logger.error(
                    "Email алдаа: status={} subject={!r}",
                    getattr(response, "status_code", "?"),
                    subject,
                )
            return ok
        except Exception:  # noqa: BLE001
            logger.exception("Email явуулах үед алдаа гарлаа.")
            return False


# ---------------------------------------------------------------------------
# Convenience
# ---------------------------------------------------------------------------
_default_sender: Optional[EmailSender] = None


def send_email(*, subject: str, body: str, html: Optional[str] = None) -> bool:
    """Анхдагч EmailSender-аар имэйл явуулах товчлол."""
    global _default_sender
    if _default_sender is None:
        _default_sender = EmailSender()
    return _default_sender.send(subject=subject, body=body, html=html)
