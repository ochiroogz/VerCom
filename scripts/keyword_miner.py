"""keyword_miner.py — Mine SeasonalKeyword candidates from live data.

Зорилго:
    SeasonalKeywords-д байхгүй боловч Ably top-ранжид байнга гарч байдаг
    Korean noun-уудыг илрүүлж, manual review-д санал болгох.

Approach (simple, non-ML):
    1. Бүх Products.ProductName + RankingSnapshots.ProductName татах
    2. Simple Korean substring tokenizer (2-4 Hangul chars)
    3. Frequency count хийх
    4. Existing keywords-тай cross-check — зөвхөн шинэ candidate буцаах
    5. Optionally filter by date range (e.g., "last 7 days" to catch emerging trends)

Output:
    Markdown table with:
      - Candidate token
      - Occurrence count
      - First seen / Last seen
      - Example product titles
      - Suggested polarity (Include/Exclude) — heuristic-based

Usage:
    python scripts/keyword_miner.py                      # last 7 days, top 30
    python scripts/keyword_miner.py --days 30 --top 50
    python scripts/keyword_miner.py --output candidates.md
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv(override=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import get_db  # noqa: E402


# =============================================================================
# Tokenizer — Korean noun-ish extraction without heavy NLP
# =============================================================================
# Strategy: sliding window of 2-4 Hangul chars. Heuristics filter noise:
#   - Must be pure Hangul (no digits/latin/punct)
#   - Length 2 (single syllable combos like "니트") usually too noisy; allow
#     only known-priority length 2 tokens if frequent enough
#   - Stopwords (color names, sizes, numbers) filtered
_HANGUL_RE = re.compile(r"[가-힣]+")

# Stopwords: common color names, sizes, generic modifiers
_STOPWORDS = {
    # Colors
    "블랙", "화이트", "그레이", "그래이", "네이비", "블루", "레드", "그린", "옐로우",
    "핑크", "브라운", "베이지", "카키", "아이보리", "버건디", "머스타드", "퍼플",
    "보라", "초록", "파랑", "빨강", "노랑", "갈색", "검정", "흰색", "주황",
    "컬러", "컬러웨이", "다크", "라이트",
    # Sizes + counts
    "사이즈", "라지", "스몰", "미디움", "프리",
    # Generic shopping words
    "상품", "제품", "브랜드", "쿠폰", "배송", "할인", "특가", "기획",
    "이벤트", "한정", "신상", "정품", "무료", "오늘", "당일",
    "구매", "주문", "예약", "발송", "도착", "오픈", "사이트", "최저",
    "선택", "옵션", "추가", "세트", "매장",
    # Formats
    "버전", "모델", "타입", "시리즈", "에디션",
    # Very common generic
    "여성", "남성", "아이", "커플", "커플룩", "데일리", "베이직",
    "무지", "심플", "클래식", "레트로", "빈티지", "모던",
    # Decorative particles
    "으로", "에서", "에게", "처럼", "까지", "부터",
}


def tokens_from(text: str, *, min_len: int = 2, max_len: int = 4) -> Iterable[str]:
    """Extract Hangul substrings of length min_len..max_len from a product title."""
    if not text:
        return
    # Extract contiguous Hangul blocks
    for block in _HANGUL_RE.findall(text):
        for n in range(max_len, min_len - 1, -1):
            for i in range(0, len(block) - n + 1):
                tok = block[i:i + n]
                if tok in _STOPWORDS:
                    continue
                yield tok


# =============================================================================
# Polarity suggester (very simple — users should review manually)
# =============================================================================
_POLARITY_HINTS = {
    "Include": {
        "summer_season_markers": ["여름", "썸머", "쿨"],
        "summer_material": ["린넨", "리넨", "쉬폰", "메쉬", "시어"],
        "summer_shape": ["반팔", "민소매", "크롭", "반바지", "숏츠", "원피스"],
        "fall_markers": ["가을", "어텀"],
        "spring_markers": ["봄", "스프링"],
    },
    "Exclude": {
        "winter_outer": ["패딩", "다운", "무스탕", "플리스", "목도리"],
        "winter_material": ["기모", "울", "캐시미어", "코듀로이"],
        "winter_shape": ["터틀넥", "목폴라", "어그"],
    },
}


def suggest_polarity(token: str) -> str | None:
    """Heuristic: if a token contains a known season-related substring, suggest."""
    for token_group in _POLARITY_HINTS["Include"].values():
        for hint in token_group:
            if hint in token:
                return "Include"
    for token_group in _POLARITY_HINTS["Exclude"].values():
        for hint in token_group:
            if hint in token:
                return "Exclude"
    return None


# =============================================================================
# Main mining
# =============================================================================
def main() -> int:
    parser = argparse.ArgumentParser(description="Mine seasonal keyword candidates")
    parser.add_argument("--days", type=int, default=7,
                        help="Look-back window in days (default 7)")
    parser.add_argument("--top", type=int, default=30,
                        help="Top N candidates to surface (default 30)")
    parser.add_argument("--min-count", type=int, default=2,
                        help="Minimum occurrences to consider (default 2)")
    parser.add_argument("--output", type=str, default=None,
                        help="Write output to Markdown file (default stdout)")
    parser.add_argument("--include-tagged", action="store_true",
                        help="Also include already-tagged keywords (default: hide)")
    args = parser.parse_args()

    db = get_db()

    print(f"[INFO] Mining candidates from last {args.days} days, top {args.top}", file=sys.stderr)

    # 1. Pull existing tagged keywords to skip
    existing = set()
    try:
        rows = db.query_dict(
            "SELECT DISTINCT NormalizedKeyword FROM SeasonalKeywords WHERE IsActive = 1"
        )
        existing = {r["NormalizedKeyword"] for r in rows}
        print(f"[INFO] Known tagged keywords: {len(existing)}", file=sys.stderr)
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] SeasonalKeywords unreachable: {e}", file=sys.stderr)

    # 2. Fetch product titles from the window
    rows = db.query_dict(
        f"""
        SELECT DISTINCT TOP 5000
               rs.ProductURL,
               COALESCE(rs.ProductName, p.ProductName) AS Title,
               rs.SnapshotAt
          FROM RankingSnapshots rs
          LEFT JOIN Products p ON p.SourceURL = rs.ProductURL
         WHERE rs.SnapshotAt >= DATEADD(DAY, -{int(args.days)}, SYSUTCDATETIME())
           AND COALESCE(rs.ProductName, p.ProductName) IS NOT NULL
         ORDER BY rs.SnapshotAt DESC
        """
    )
    print(f"[INFO] Analysing {len(rows)} product titles", file=sys.stderr)

    # 3. Tokenize + count
    counts: Counter = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    first_seen: dict[str, object] = {}
    last_seen: dict[str, object] = {}

    for r in rows:
        title = r["Title"] or ""
        snap_at = r["SnapshotAt"]
        seen = set()
        for tok in tokens_from(title):
            if tok in seen:
                continue
            seen.add(tok)
            counts[tok] += 1
            if len(examples[tok]) < 3:
                examples[tok].append(title[:60])
            if tok not in first_seen or snap_at < first_seen[tok]:
                first_seen[tok] = snap_at
            if tok not in last_seen or snap_at > last_seen[tok]:
                last_seen[tok] = snap_at

    # 4. Filter + sort
    candidates = []
    for tok, cnt in counts.most_common():
        if cnt < args.min_count:
            break
        if not args.include_tagged and tok in existing:
            continue
        if len(tok) < 2:
            continue
        candidates.append((tok, cnt))
        if len(candidates) >= args.top:
            break

    # 5. Render markdown
    lines = [
        f"# Seasonal Keyword Candidates — last {args.days} days",
        "",
        f"Source: {len(rows)} product titles from RankingSnapshots.",
        f"Existing tagged keywords: {len(existing)} (skipped unless --include-tagged).",
        "",
        "| Rank | Token | Count | Suggested | First seen | Examples |",
        "|---:|---|---:|---|---|---|",
    ]

    for rank, (tok, cnt) in enumerate(candidates, 1):
        hint = suggest_polarity(tok) or ""
        fs = first_seen.get(tok)
        fs_str = fs.strftime("%m-%d %H:%M") if hasattr(fs, "strftime") else str(fs)[:16]
        ex = examples[tok][0] if examples[tok] else ""
        ex_trim = ex.replace("|", "/")[:50]
        lines.append(
            f"| {rank} | `{tok}` | {cnt} | {hint} | {fs_str} | {ex_trim} |"
        )

    lines.append("")
    lines.append("## Next steps")
    lines.append("")
    lines.append("1. Review each candidate — reject generic/noise tokens.")
    lines.append("2. For promising ones, add to `SeasonalKeywords` table:")
    lines.append("")
    lines.append("   ```sql")
    lines.append("   INSERT INTO SeasonalKeywords (Keyword, NormalizedKeyword, Season, Polarity, Priority, Category, Source)")
    lines.append("   VALUES (N'<token>', N'<token>', 'Summer', 'Include', 2, 'Top', 'DataDerived');")
    lines.append("   ```")
    lines.append("")
    lines.append("3. Re-run TrendHunter — new tags appear automatically (60s cache TTL).")

    output = "\n".join(lines)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"[OK] Written to {args.output}", file=sys.stderr)
    else:
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
