"""Shared dataclasses (Pydantic) used across the ingestion pipeline."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field


class VideoAsset(BaseModel):
    """yt-dlp output: a downloaded video + extracted audio."""
    video_id: str
    title: str
    url: str
    duration_s: float
    mp4_path: Path
    mp3_path: Path
    work_dir: Path             # all per-video artifacts live here
    uploader: Optional[str] = None
    upload_date: Optional[str] = None


class TranscriptSegment(BaseModel):
    """A single Whisper segment."""
    seg_id: int
    start_s: float
    end_s: float
    text: str
    avg_logprob: Optional[float] = None
    no_speech_prob: Optional[float] = None


class TranscriptResult(BaseModel):
    video_id: str
    language: str
    duration_s: float
    segments: list[TranscriptSegment]

    @property
    def full_text(self) -> str:
        return "\n".join(s.text.strip() for s in self.segments)


class Scene(BaseModel):
    """A scene from PySceneDetect with one representative keyframe."""
    scene_id: int
    start_s: float
    end_s: float
    frame_path: Path

    @property
    def midpoint_s(self) -> float:
        return (self.start_s + self.end_s) / 2

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


class FrameDescription(BaseModel):
    """Claude Vision output for one frame."""
    scene_id: int
    description: str           # Korean, what the frame shows
    ocr_text: str              # Korean text visible in the frame
    is_slide: bool = False     # Heuristic: text-heavy slide vs talking head
    confidence: float = 1.0
    raw_response: Optional[str] = None


class Chunk(BaseModel):
    """One unit of multimodal knowledge — aligns scene + transcript + frame."""
    chunk_id: str              # f"{video_id}__c{scene_id:04d}"
    video_id: str
    video_title: str
    scene_id: int
    start_s: float
    end_s: float
    transcript_text: str       # transcript segments overlapping this scene
    frame_path: Path
    frame_description: str
    ocr_text: str
    embedding: Optional[list[float]] = None
    embedding_dim: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def to_searchable_text(self) -> str:
        """Combined text used for keyword/BM25 fallback search."""
        parts = [
            f"[{self.video_title} @ {_fmt_ts(self.start_s)}]",
            self.transcript_text,
            "",
            "[Frame description]",
            self.frame_description,
        ]
        if self.ocr_text:
            parts.extend(["", "[OCR Korean]", self.ocr_text])
        return "\n".join(p for p in parts if p)


def _fmt_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_ts(seconds: float) -> str:
    """Public alias used by other modules."""
    return _fmt_ts(seconds)


class StepStatus(BaseModel):
    """Marker file used for resumable pipeline."""
    step: str
    status: str                # "ok" | "failed" | "skipped"
    finished_at: datetime
    duration_s: float
    detail: dict[str, Any] = Field(default_factory=dict)
