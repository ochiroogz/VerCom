"""cleanup_dev_notes.py — docs/dev-notes/ дотор хуримтлагдсан scraper API
debug dump-уудыг age-аар шүүж устгана.

Зорилго:
    Cursor / агент session-ы token-зардлыг бууруулах. `ably_scraper` нь
    `scrape_search()` 0 product буцаасан тохиолдолд capture-уудыг бүрэн
    хадгалдаг (зарим body 160KB+). Хэдэн ширхэг хадгалагдсан бол
    Cursor-ын chat context-д шууд орох эрсдэлтэй.

Хэрэглээ:
    python -m scripts.cleanup_dev_notes               # >7 хоног хуучин файл устгана
    python -m scripts.cleanup_dev_notes --days 1      # >1 хоног
    python -m scripts.cleanup_dev_notes --dry-run     # юу устгахаа л харуулна
    python -m scripts.cleanup_dev_notes --all         # бүх matching pattern бүрд

Бичигдэх pattern (бүгд `docs/dev-notes/`-д):
    - ably-search-bodies-*.json      (full API JSON dump, 100KB+)
    - ably-search-capture-*.json     (URL+sample meta)
    - ably-search-probe-*.json       (probe runner output)
    - keyword-candidates-*.md        (keyword-miner reports)
    - naver/                         (Naver scraper subfolder)

`.gitignore`-д аль хэдийн орсон тул git хэзээ ч track хийдэггүй — энэ скрипт
зөвхөн локал disk + Cursor index-ийг цэвэрлэх зорилготой.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

PATTERNS: tuple[str, ...] = (
    "ably-search-bodies-*.json",
    "ably-search-capture-*.json",
    "ably-search-probe-*.json",
    "keyword-candidates-*.md",
)
SUBDIRS_FULL_WIPE: tuple[str, ...] = ("naver",)


def _iter_targets(root: Path) -> list[Path]:
    files: list[Path] = []
    for pat in PATTERNS:
        files.extend(root.glob(pat))
    for sub in SUBDIRS_FULL_WIPE:
        sd = root / sub
        if sd.is_dir():
            files.extend(p for p in sd.rglob("*") if p.is_file())
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--days", type=float, default=7.0,
        help="Хэдэн хоногоос хуучин файл устгах (default 7)",
    )
    parser.add_argument(
        "--all", action="store_true",
        help="Age-ийг үл хайхрах — бүх matching файлыг устгана",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Юу устгах ёстойг л хэвлэнэ, бодит устгал хийхгүй",
    )
    parser.add_argument(
        "--root", type=Path,
        default=Path(__file__).resolve().parents[1] / "docs" / "dev-notes",
        help="docs/dev-notes path (default: repo root-аас auto-detect)",
    )
    args = parser.parse_args()

    root: Path = args.root
    if not root.exists():
        print(f"!! {root} оршихгүй — алгасъя.")
        return 0

    cutoff = time.time() - args.days * 86_400
    targets = _iter_targets(root)
    if not targets:
        print(f"-- {root}-д цэвэрлэх target алга.")
        return 0

    total_bytes = 0
    deleted = 0
    skipped = 0
    for f in sorted(targets):
        try:
            mtime = f.stat().st_mtime
            size = f.stat().st_size
        except OSError:
            continue
        if not args.all and mtime > cutoff:
            skipped += 1
            continue
        rel = f.relative_to(root)
        if args.dry_run:
            print(f"  DRY  {rel}  ({size/1024:.1f} KB)")
        else:
            try:
                f.unlink()
                print(f"  rm   {rel}  ({size/1024:.1f} KB)")
                deleted += 1
                total_bytes += size
            except OSError as exc:
                print(f"  !!   {rel} устгалт амжилтгүй: {exc}")

    if args.dry_run:
        print(f"\n[dry-run] {len(targets) - skipped} файл, {skipped} skipped")
    else:
        print(
            f"\nDone. устгасан: {deleted} файл, "
            f"~{total_bytes/1024:.1f} KB чөлөөлөв. skipped (фреш): {skipped}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
