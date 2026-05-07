"""Generate Naver keyword seeds from Naver DataLab Shopping Insight."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from loguru import logger

from src.tools.platforms.naver_datalab import (
    fetch_datalab_home,
    parse_shopping_keywords,
    score_keywords,
)
from src.utils.logging import configure_logging


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()

    parser = argparse.ArgumentParser(description="Generate Naver keyword seeds from DataLab")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--out", type=str, default="./config/naver_keywords.datalab.txt")
    parser.add_argument("--report", type=str, default="./docs/dev-notes/naver/datalab-keywords.md")
    parser.add_argument("--include-brandish", action="store_true",
                        help="Keep brand-like terms in the generated seed list")
    args = parser.parse_args()

    html = fetch_datalab_home()
    rows = parse_shopping_keywords(html)
    scored = score_keywords(rows, top_n=args.top, include_brandish=args.include_brandish)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        "\n".join(["# Generated from Naver DataLab Shopping Insight"] + [s.keyword for s in scored]) + "\n",
        encoding="utf-8",
    )

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_render_report(scored, len(rows)), encoding="utf-8")

    logger.info("DataLab rows={} seeds={} -> {}", len(rows), len(scored), out_path)
    logger.info("DataLab report -> {}", report_path)
    return 0 if scored else 1


def _render_report(scored, row_count: int) -> str:
    lines = [
        "# Naver DataLab Keyword Seeds",
        "",
        f"Source rows: {row_count}",
        "",
        "| Rank | Keyword | Score | Latest | Latest rank | Appearances | Best | Avg | Momentum |",
        "|---:|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for i, item in enumerate(scored, 1):
        lines.append(
            f"| {i} | {item.keyword} | {item.score:.1f} | {item.latest_date} "
            f"| {item.latest_rank} | {item.appearances} | {item.best_rank} "
            f"| {item.average_rank:.1f} | {item.momentum:+.1f} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
