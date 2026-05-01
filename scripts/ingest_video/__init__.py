"""VerCom Video Knowledge Ingestion Pipeline.

5 YouTube link → Whisper transcript → Scene frames → Claude Vision OCR
→ Voyage Multimodal-3 embeddings → searchable knowledge base.

Хэрэглэх:
    python -m scripts.ingest_video.pipeline ingest \\
        --urls https://youtu.be/XXX https://youtu.be/YYY ...
"""
from .models import Chunk, FrameDescription, Scene, TranscriptSegment, VideoAsset

__all__ = [
    "Chunk",
    "FrameDescription",
    "Scene",
    "TranscriptSegment",
    "VideoAsset",
]
