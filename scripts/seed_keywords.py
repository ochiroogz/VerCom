"""seed_keywords.py — Seed `Keywords` хүснэгтийг файл болон CLI-ээс.

Хэрэглээ:
    # 1) `config/naver_keywords.txt`-аас seed (default)
    python -m scripts.seed_keywords

    # 2) Тодорхой brand-д хамруулж seed
    python -m scripts.seed_keywords --brand F_BRAND

    # 3) Файлыг override
    python -m scripts.seed_keywords --file config/my_keywords.txt

    # 4) CLI-аар нэмэх
    python -m scripts.seed_keywords --add "원피스" --add "셔츠"

Idempotent — ижил `(BrandID, NormalizedTerm)`-той үгийг дахин нэмэхгүй.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from loguru import logger

from src.db import get_db
from src.knowledge import load_brand
from src.utils.logging import configure_logging


DEFAULT_FILE = Path("config/naver_keywords.txt")


def _read_terms(path: Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"Keyword file not found: {path}")
    terms: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        terms.append(line)
    return terms


def main() -> int:
    configure_logging()
    parser = argparse.ArgumentParser(description="Seed Keywords table")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE,
                        help="Үгсийн жагсаалт-тай файл (default: config/naver_keywords.txt)")
    parser.add_argument("--brand", type=str, default=None,
                        help="Brand code (e.g. F_BRAND). NULL = global keyword.")
    parser.add_argument("--add", action="append", default=None,
                        help="Шууд CLI-аас нэмэх үг (repeatable). Файлыг орлоно.")
    parser.add_argument("--source", type=str, default="manual",
                        help="Source шошго: manual | datalab | derived")
    args = parser.parse_args()

    brand_id = None
    if args.brand:
        brand = load_brand(args.brand)
        brand_id = brand.brand_id
        logger.info("Brand-scoped seed: {} (ID={})", brand.brand_code, brand_id)
    else:
        logger.info("Global keyword seed (BrandID = NULL)")

    if args.add:
        terms = list(args.add)
        logger.info("CLI-аас {} term нэмэх", len(terms))
    else:
        terms = _read_terms(args.file)
        logger.info("File-аас уншсан: {} term", len(terms))

    if not terms:
        logger.warning("Нэмэх үг алга, гарах")
        return 1

    db = get_db()
    new_count = 0
    update_count = 0
    for term in terms:
        kid, is_new = db.upsert_keyword(
            term=term, brand_id=brand_id, source=args.source, is_active=True,
        )
        if is_new:
            new_count += 1
            logger.info("  [+] new id={} term={!r}", kid, term)
        else:
            update_count += 1
            logger.debug("  [.] existing id={} term={!r}", kid, term)

    logger.success(
        "Seed дууслаа: {} нийт, {} шинэ, {} update",
        len(terms), new_count, update_count,
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
