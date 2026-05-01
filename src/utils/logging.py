"""logging.py — `loguru` тохируулга.

Энэ модулийг нэг л удаа `configure_logging()`-ээр дуудаж файл/консольд
бичих формат, log rotation-ыг бэлддэг.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()

_CONFIGURED = False


def configure_logging(
    *,
    log_dir: Optional[str] = None,
    level: Optional[str] = None,
    rotation: str = "10 MB",
    retention: str = "30 days",
) -> None:
    """`loguru` logger-ийг тохируулна (idempotent)."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_dir = log_dir or os.getenv("LOG_DIR", "./logs")
    level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()

    Path(log_dir).mkdir(parents=True, exist_ok=True)

    # Console
    logger.remove()
    logger.add(
        sys.stderr,
        level=level,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        backtrace=True,
        diagnose=False,
    )

    # Файл — өдөр бүрд тусдаа файл, JSON хэлбэрээр
    logger.add(
        Path(log_dir) / "vercom_{time:YYYY-MM-DD}.log",
        level=level,
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
        format="{time:YYYY-MM-DDTHH:mm:ss.SSSZ} | {level} | {name}:{function}:{line} | {message}",
        backtrace=True,
        diagnose=False,
    )

    _CONFIGURED = True
    logger.debug("Logging configured: level={}, dir={}", level, log_dir)
