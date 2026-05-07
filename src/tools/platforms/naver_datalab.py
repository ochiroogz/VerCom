"""Naver DataLab shopping keyword scraper.

DataLab is useful as the *keyword seed* source:
    DataLab daily top terms -> choose promising keywords -> Naver Shopping product miner.

It does not provide product-level purchase/like counts, so it complements rather
than replaces `naver_scraper.py`.
"""
from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass
from datetime import date
from html import unescape
from typing import Optional
from urllib.parse import unquote


@dataclass(frozen=True, slots=True)
class DatalabKeywordRank:
    ranked_date: date
    rank: int
    keyword: str
    category: str = "패션의류"


@dataclass(frozen=True, slots=True)
class DatalabKeywordScore:
    keyword: str
    latest_rank: int
    latest_date: date
    appearances: int
    best_rank: int
    average_rank: float
    momentum: float
    score: float


_RANK_BLOCK_RE = re.compile(
    r'<span class="title_cell">(?P<date>\d{4}\.\d{2}\.\d{2})\.[^<]*</span>'
    r"(?P<body>.*?)</ul>",
    re.S,
)
_ITEM_RE = re.compile(
    r'<a href="/shoppingInsight/sKeyword\.naver\?keyword=(?P<href>[^"]+)"[^>]*>\s*'
    r'<em class="num">(?P<rank>\d+)</em>\s*'
    r'<span class="title">(?P<title>.*?)</span>',
    re.S,
)

BRANDISH_KEYWORDS = {
    "올리비아로렌",
    "에고이스트",
    "럭키슈에뜨",
    "잇미샤",
    "잇미샤원피스",
    "제시뉴욕",
    "에이블앤코",
    "시슬리",
    "시슬리원피스",
    "모조에스핀",
    "써스데이아일랜드",
    "아디다스",
    "아디다스바람막이",
}


def fetch_datalab_home() -> str:
    req = urllib.request.Request(
        "https://datalab.naver.com/",
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_shopping_keywords(html: str, *, category: str = "패션의류") -> list[DatalabKeywordRank]:
    rows: list[DatalabKeywordRank] = []
    for block in _RANK_BLOCK_RE.finditer(html):
        ranked_date = _parse_date(block.group("date"))
        for item in _ITEM_RE.finditer(block.group("body")):
            keyword = unescape(item.group("title")).strip()
            if not keyword:
                keyword = unquote(item.group("href")).strip()
            rows.append(
                DatalabKeywordRank(
                    ranked_date=ranked_date,
                    rank=int(item.group("rank")),
                    keyword=keyword,
                    category=category,
                )
            )
    return rows


def score_keywords(
    rows: list[DatalabKeywordRank],
    *,
    top_n: int = 20,
    include_brandish: bool = False,
) -> list[DatalabKeywordScore]:
    """Score repeated DataLab keywords by recency, frequency, rank, and momentum."""
    by_keyword: dict[str, list[DatalabKeywordRank]] = {}
    for row in rows:
        by_keyword.setdefault(row.keyword, []).append(row)

    scored: list[DatalabKeywordScore] = []
    latest_overall = max((r.ranked_date for r in rows), default=None)
    for keyword, items in by_keyword.items():
        if not include_brandish and is_brandish_keyword(keyword):
            continue
        items = sorted(items, key=lambda r: r.ranked_date)
        latest = items[-1]
        ranks = [i.rank for i in items]
        appearances = len(items)
        best_rank = min(ranks)
        average_rank = sum(ranks) / appearances
        first_rank = items[0].rank
        latest_rank = latest.rank
        momentum = float(first_rank - latest_rank)  # positive = rank improved
        recency = 3.0 if latest_overall and latest.ranked_date == latest_overall else 0.0
        score = (
            appearances * 2.0
            + (11 - best_rank) * 1.5
            + (11 - average_rank) * 0.8
            + momentum * 0.7
            + recency
        )
        scored.append(
            DatalabKeywordScore(
                keyword=keyword,
                latest_rank=latest_rank,
                latest_date=latest.ranked_date,
                appearances=appearances,
                best_rank=best_rank,
                average_rank=average_rank,
                momentum=momentum,
                score=score,
            )
        )

    scored.sort(
        key=lambda s: (
            s.score,
            s.appearances,
            -s.latest_rank,
            -s.best_rank,
        ),
        reverse=True,
    )
    return scored[:top_n]


def is_brandish_keyword(keyword: str) -> bool:
    compact = (keyword or "").replace(" ", "").lower()
    return any(b.lower() in compact for b in BRANDISH_KEYWORDS)


def latest_seed_keywords(
    *,
    top_n: int = 20,
    include_brandish: bool = False,
) -> list[DatalabKeywordScore]:
    html = fetch_datalab_home()
    rows = parse_shopping_keywords(html)
    return score_keywords(rows, top_n=top_n, include_brandish=include_brandish)


def _parse_date(raw: str) -> date:
    y, m, d = [int(part) for part in raw.split(".")]
    return date(y, m, d)
