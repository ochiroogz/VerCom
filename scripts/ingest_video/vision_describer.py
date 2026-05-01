"""vision_describer.py — Claude Vision-аар scene frame тус бүрийг "ойлгох".

Frame бүрд дараах гарна:
    1. `description` — Korean дээр тайлбар: subject, slide vs talking-head, 
       чухал visual cue
    2. `ocr_text`   — Frame дээрх Korean текст (slide, captions, subtitles)
    3. `is_slide`   — Heuristic flag

Concurrent (`INGEST_VISION_CONCURRENCY`) ажиллана. Cache: 
    <work_dir>/frame_descriptions.json
"""
from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from typing import Optional

from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from tqdm.asyncio import tqdm_asyncio

from .config import IngestSettings
from .models import FrameDescription, Scene


# Сэдвийн нийтлэг тайлбар JSON хүлээж буй гэдгээ Claude-д ойлгуулах prompt
_PROMPT = """당신은 한국어 비즈니스 강의 영상의 한 장면(frame)을 분석합니다.
이미지를 보고 아래 JSON 스키마에 정확히 맞게 한국어로 응답하세요.
설명 외 텍스트 금지, 마크다운 금지, JSON 만 출력.

{{
  "description": "<이 장면이 무엇을 보여주는지 1-3문장 한국어 설명. 강사가 말하는 장면인지, 슬라이드/도표인지, 화면 공유인지 명시>",
  "ocr_text": "<이미지에 보이는 한국어 텍스트를 그대로 옮겨 적기. 없으면 빈 문자열>",
  "is_slide": <true if mostly text/diagram slide else false>,
  "key_concepts": ["<강의 흐름상 이 장면에서 강조되는 핵심 키워드 0-5개>"]
}}"""


class VisionClient:
    """Claude Vision wrapper. Async, concurrent, cached."""

    def __init__(self, settings: IngestSettings) -> None:
        self.settings = settings
        # Lazy import — anthropic suugaagvi bol garaagvi
        from anthropic import AsyncAnthropic

        if not settings.anthropic_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY олдсонгүй. .env-д нэмнэ үү."
            )
        self._client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._semaphore = asyncio.Semaphore(settings.vision_concurrency)

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        reraise=True,
    )
    async def _describe_one(self, scene: Scene) -> FrameDescription:
        async with self._semaphore:
            img_b64 = base64.standard_b64encode(scene.frame_path.read_bytes()).decode("ascii")
            msg = await self._client.messages.create(
                model=self.settings.vision_model,
                max_tokens=600,
                temperature=0.2,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": img_b64,
                            },
                        },
                        {"type": "text", "text": _PROMPT},
                    ],
                }],
            )
            raw = msg.content[0].text if msg.content else "{}"
            return self._parse_response(scene, raw)

    @staticmethod
    def _parse_response(scene: Scene, raw: str) -> FrameDescription:
        # Claude заримдаа ```json ... ``` wrapper хийдэг — clean
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.lower().startswith("json"):
                text = text[4:]
            text = text.strip()
            if text.endswith("```"):
                text = text[:-3].strip()
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            logger.warning("Vision JSON parse алдаа scene={}: {!r}", scene.scene_id, text[:120])
            data = {"description": text[:300], "ocr_text": "", "is_slide": False}
        return FrameDescription(
            scene_id=scene.scene_id,
            description=str(data.get("description", "")).strip(),
            ocr_text=str(data.get("ocr_text", "")).strip(),
            is_slide=bool(data.get("is_slide", False)),
            confidence=1.0,
            raw_response=raw,
        )

    async def describe_many(self, scenes: list[Scene]) -> list[FrameDescription]:
        tasks = [self._describe_one(s) for s in scenes]
        return await tqdm_asyncio.gather(*tasks, desc="Claude Vision")


def describe_frames(
    scenes: list[Scene],
    settings: IngestSettings,
    work_dir: Path,
    *,
    force: bool = False,
) -> list[FrameDescription]:
    """Sync entry point — Claude Vision-ийг scene бүрд дуудаж кешлэнэ."""
    cache_path = work_dir / "frame_descriptions.json"

    cached: dict[int, FrameDescription] = {}
    if cache_path.exists() and not force:
        cached_data = json.loads(cache_path.read_text(encoding="utf-8"))
        for d in cached_data:
            fd = FrameDescription.model_validate(d)
            cached[fd.scene_id] = fd
        logger.info("[skip] {} cached frame descriptions", len(cached))

    pending = [s for s in scenes if s.scene_id not in cached]
    if not pending:
        return [cached[s.scene_id] for s in scenes if s.scene_id in cached]

    cost_estimate = settings.estimate_vision_cost(len(pending))
    logger.warning(
        "[vision] {} new frames → est. cost ~${:.2f} ({})",
        len(pending), cost_estimate, settings.vision_model,
    )

    client = VisionClient(settings)
    new_descs = asyncio.run(client.describe_many(pending))

    for d in new_descs:
        cached[d.scene_id] = d

    # Persist
    all_descs = [cached[s.scene_id] for s in scenes if s.scene_id in cached]
    cache_path.write_text(
        json.dumps([d.model_dump(exclude_none=True) for d in all_descs],
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.success("[vision] {} descriptions saved → {}", len(all_descs), cache_path)
    return all_descs
