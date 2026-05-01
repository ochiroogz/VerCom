"""chunker.py — Scene + Transcript-уудыг timestamp-аар align хийж `Chunk` болгох.

Logic:
    Scene S_i (start_s, end_s) бүрд:
        - тухайн scene-тэй давхцах transcript segments-ийг олно
        - text-ийг concat хийж `transcript_text` болгоно
        - frame description + ocr-той хамтад нэг `Chunk` болгоно
"""
from __future__ import annotations

from typing import Optional

from loguru import logger

from .models import (
    Chunk,
    FrameDescription,
    Scene,
    TranscriptResult,
    VideoAsset,
)


def align_chunks(
    asset: VideoAsset,
    transcript: TranscriptResult,
    scenes: list[Scene],
    descriptions: list[FrameDescription],
) -> list[Chunk]:
    """Scene-аар анхдагч chunk үүсгэж, тухайн scene-ний интервалд багтах
    transcript-ийг merge хийнэ.
    """
    desc_by_id: dict[int, FrameDescription] = {d.scene_id: d for d in descriptions}
    chunks: list[Chunk] = []

    for scene in scenes:
        # Хэрэв scene-ний end_s placeholder (resume mode) бол дараагийн scene-ийн
        # start-аар нөхнө
        end_s = scene.end_s
        if end_s <= scene.start_s + 1.5:
            next_start = _next_start(scenes, scene.scene_id, transcript.duration_s)
            end_s = next_start

        overlapping = [
            seg for seg in transcript.segments
            if seg.end_s > scene.start_s and seg.start_s < end_s
        ]
        text = " ".join(s.text.strip() for s in overlapping if s.text.strip()).strip()

        desc = desc_by_id.get(scene.scene_id)
        chunk = Chunk(
            chunk_id=f"{asset.video_id}__c{scene.scene_id:04d}",
            video_id=asset.video_id,
            video_title=asset.title,
            scene_id=scene.scene_id,
            start_s=scene.start_s,
            end_s=end_s,
            transcript_text=text,
            frame_path=scene.frame_path,
            frame_description=(desc.description if desc else ""),
            ocr_text=(desc.ocr_text if desc else ""),
        )
        chunks.append(chunk)

    logger.info(
        "[chunker] {} chunks (scenes={}, transcripts={})",
        len(chunks), len(scenes), len(transcript.segments),
    )
    return chunks


def _next_start(scenes: list[Scene], current_id: int, fallback: float) -> float:
    """Resume mode-д scene.end_s placeholder болсон үед дараагийн scene-ийн
    start-аар орлуулна.
    """
    for s in scenes:
        if s.scene_id == current_id + 1:
            return s.start_s
    return fallback
