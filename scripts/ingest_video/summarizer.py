"""summarizer.py — Claude (Opus default)-аар видео тус бүрд structured
Markdown summary үүсгэнэ.

Output:
    <work_dir>/SUMMARY.md
        - Topic
        - Key concepts (bullet)
        - Business rules / actionable insights
        - Notable timestamps (deep-link)
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from loguru import logger
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import IngestSettings
from .models import Chunk, FrameDescription, TranscriptResult, VideoAsset, fmt_ts


_SUMMARY_PROMPT = """당신은 한국 패션 e-commerce 비즈니스 강의를 분석하는 시니어 비즈니스 애널리스트입니다.

아래는 YouTube 강의의 (1) 음성 전체 자막, (2) 주요 화면 캡처에 대한 설명/OCR입니다.
이 자료를 바탕으로 한국어 마크다운 요약을 작성하세요.

다음 섹션을 반드시 포함하세요:

## 1. 강의 주제 한 줄 요약
## 2. 핵심 개념 (5–10개 bullet)
## 3. 실행 가능한 비즈니스 규칙 (Actionable Rules)
   - 시스템에 코드로 구현할 수 있는 조건/임계값/플로우
   - 형식: `규칙: <조건> → <행동>`
## 4. 도구 / 플랫폼 언급
   - Ably, Sinsang, EzAdmin, Cafe24 MarketPlus 등 언급된 도구
## 5. 위험 / 함정 (Pitfalls)
## 6. 중요한 타임스탬프 5–10개
   - 형식: `[HH:MM:SS] <한 줄 요약>`

규칙:
- 한국어로만 작성
- 추측 금지 — 자료에 없는 내용은 적지 마세요
- 마크다운 코드블록(```) 사용 금지 (출력 자체는 마크다운)

---

[강의 제목]
{title}

[음성 자막]
{transcript}

[화면 분석 (시간순)]
{frames}
"""


@retry(
    retry=retry_if_exception_type(Exception),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=4, max=30),
    reraise=True,
)
def summarize_video(
    asset: VideoAsset,
    transcript: TranscriptResult,
    descriptions: list[FrameDescription],
    chunks: list[Chunk],
    settings: IngestSettings,
    *,
    force: bool = False,
) -> Path:
    out_path = asset.work_dir / "SUMMARY.md"
    if out_path.exists() and not force:
        logger.info("[skip] summary exists: {}", out_path)
        return out_path

    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY missing.")

    from anthropic import Anthropic

    client = Anthropic(api_key=settings.anthropic_api_key)

    transcript_text = _truncate(transcript.full_text, max_chars=80_000)
    frames_block = _format_frames(descriptions, chunks, max_items=80)

    prompt = _SUMMARY_PROMPT.format(
        title=asset.title,
        transcript=transcript_text,
        frames=frames_block,
    )

    logger.info(
        "[summary] model={} | transcript={}ch | frames={}",
        settings.summary_model, len(transcript_text), len(descriptions),
    )

    msg = client.messages.create(
        model=settings.summary_model,
        max_tokens=4000,
        temperature=0.3,
        messages=[{"role": "user", "content": prompt}],
    )
    body = msg.content[0].text if msg.content else ""

    md = (
        f"# Summary — {asset.title}\n"
        f"_Source: {asset.url} | Duration: {fmt_ts(transcript.duration_s)} "
        f"| Frames analyzed: {len(descriptions)}_\n\n"
        f"{body}\n"
    )
    out_path.write_text(md, encoding="utf-8")
    logger.success("[summary] → {}", out_path)
    return out_path


def _truncate(text: str, *, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    head = text[: int(max_chars * 0.6)]
    tail = text[-int(max_chars * 0.4) :]
    return f"{head}\n…\n[중간 생략 — 너무 길어서]\n…\n{tail}"


def _format_frames(
    descriptions: list[FrameDescription],
    chunks: list[Chunk],
    *,
    max_items: int = 80,
) -> str:
    """Frame-уудыг timestamp-аар sort хийж compact formatted block болгох."""
    by_id = {c.scene_id: c for c in chunks}
    items = []
    for d in descriptions[:max_items]:
        chunk = by_id.get(d.scene_id)
        ts = fmt_ts(chunk.start_s) if chunk else "??"
        flag = "📊 SLIDE" if d.is_slide else "🎤"
        line = f"[{ts}] {flag} {d.description}"
        if d.ocr_text:
            line += f"\n   ↳ OCR: {d.ocr_text[:240]}"
        items.append(line)
    return "\n".join(items)
