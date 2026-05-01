"""Centralised configuration for the ingestion pipeline.

Бүх тохиргоог `.env`-ээс уншиж, type-safe Pydantic model болгож өгнө.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class IngestSettings(BaseSettings):
    """Pipeline-ийн бүх тохиргоо.

    `.env` нь project root-д байх ёстой. Variable нэрс нь `INGEST_*` prefix-тэй.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- API keys (no prefix to match common convention) ---
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    voyage_api_key: str = Field(default="", alias="VOYAGE_API_KEY")

    # --- Models ---
    vision_model: str = Field("claude-sonnet-4-5", alias="INGEST_VISION_MODEL")
    summary_model: str = Field("claude-opus-4-5", alias="INGEST_SUMMARY_MODEL")
    embed_model: str = Field("voyage-multimodal-3", alias="INGEST_EMBED_MODEL")

    # --- Whisper ---
    whisper_model: str = Field("large-v3", alias="INGEST_WHISPER_MODEL")
    whisper_device: Literal["auto", "cuda", "cpu"] = Field("auto", alias="INGEST_WHISPER_DEVICE")
    whisper_compute: str = Field("auto", alias="INGEST_WHISPER_COMPUTE")
    whisper_language: str = Field("ko", alias="INGEST_WHISPER_LANGUAGE")

    # --- Scene detection ---
    scene_threshold: float = Field(27.0, alias="INGEST_SCENE_THRESHOLD")
    max_frames_per_video: int = Field(400, alias="INGEST_MAX_FRAMES_PER_VIDEO")
    vision_concurrency: int = Field(4, alias="INGEST_VISION_CONCURRENCY")

    # --- Output ---
    output_dir: Path = Field(Path("./docs/course-transcripts"), alias="INGEST_OUTPUT_DIR")
    data_dir: Path = Field(Path("./data/videos"), alias="INGEST_DATA_DIR")

    # --- Cost estimation (USD per 1K input/output tokens) ---
    # Approximate Anthropic pricing — adjust if needed.
    sonnet_input_price: float = 0.003
    sonnet_output_price: float = 0.015
    opus_input_price: float = 0.015
    opus_output_price: float = 0.075
    voyage_price_per_1m: float = 0.12     # voyage-multimodal-3
    image_token_estimate: int = 1500       # avg per frame for Claude

    def ensure_dirs(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def vision_price_per_call(self) -> tuple[float, float]:
        """Returns (input_price, output_price) per 1K tokens for the chosen vision model."""
        if "opus" in self.vision_model.lower():
            return self.opus_input_price, self.opus_output_price
        return self.sonnet_input_price, self.sonnet_output_price

    def estimate_vision_cost(self, n_frames: int, output_tokens_per_frame: int = 500) -> float:
        """Rough USD cost for `n_frames` Claude Vision calls."""
        in_price, out_price = self.vision_price_per_call()
        in_tokens = n_frames * self.image_token_estimate
        out_tokens = n_frames * output_tokens_per_frame
        return (in_tokens / 1000) * in_price + (out_tokens / 1000) * out_price


_settings: IngestSettings | None = None


def get_settings() -> IngestSettings:
    """Process-singleton accessor."""
    global _settings
    if _settings is None:
        _settings = IngestSettings()
        _settings.ensure_dirs()
    return _settings
