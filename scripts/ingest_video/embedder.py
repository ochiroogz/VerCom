"""embedder.py — Voyage Multimodal-3 ашиглан Chunk бүрд (text + image) нэгдсэн
embedding гаргана. FAISS index-д persist хийнэ.

Output:
    - <work_dir>/chunks.jsonl     (per-chunk: text + frame ref + embedding vector)
    - <output_dir>/_index/<video_id>.faiss + <video_id>.meta.jsonl
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

import numpy as np
from loguru import logger
from tqdm import tqdm

from .config import IngestSettings
from .models import Chunk


# Voyage Multimodal-3 token formula: tokens_per_image = pixels / 560
# Image resize нь cost (200M free token) болон payload-ийг хэмнэнэ.
# OCR текст аль хэдийн Claude-аар extract-лагдсан тул semantic similarity-д
# 512px хангалттай.
EMBED_IMAGE_MAX_DIM = int(os.environ.get("EMBED_IMAGE_MAX_DIM", 512))

# Paid tier (payment method-тэй): 2000 RPM, 8M TPM — bottleneck байхгүй.
# Free tier-т буцаах бол: VOYAGE_BATCH=5, VOYAGE_RPM=2 .env-д тохируулна.
VOYAGE_BATCH = int(os.environ.get("VOYAGE_BATCH", 20))
EMBED_DIM = 1024          # voyage-multimodal-3 default

VOYAGE_RPM_DEFAULT = 120  # 0.5-sec interval — paid tier-д аюулгүй
_MIN_INTERVAL_S = 60.0 / float(os.environ.get("VOYAGE_RPM", VOYAGE_RPM_DEFAULT))


class VoyageEmbedder:
    """Voyage Multimodal-3 wrapper."""

    def __init__(self, settings: IngestSettings) -> None:
        self.settings = settings
        if not settings.voyage_api_key:
            raise RuntimeError("VOYAGE_API_KEY not set in .env")

        import voyageai

        self._client = voyageai.Client(api_key=settings.voyage_api_key)
        self.model = settings.embed_model

    @staticmethod
    def _build_input(chunk: Chunk) -> list:
        """Voyage multimodal-3-ийн зөв формат: interleaved [str, PIL.Image, ...] list.
        OpenAI-style dict хүлээж авдаггүй.
        """
        from PIL import Image

        text_parts = []
        if chunk.transcript_text:
            text_parts.append(f"[강의 음성]\n{chunk.transcript_text}")
        if chunk.frame_description:
            text_parts.append(f"[화면 설명]\n{chunk.frame_description}")
        if chunk.ocr_text:
            text_parts.append(f"[화면 OCR]\n{chunk.ocr_text}")
        text_blob = "\n\n".join(text_parts) or chunk.video_title

        img = Image.open(chunk.frame_path).convert("RGB")
        # Resize: free tier TPM-ийг хэмнэхийн тулд max dim-ийг хязгаарлана
        # (semantic similarity-д хангалттай нарийвчлал)
        if EMBED_IMAGE_MAX_DIM and max(img.size) > EMBED_IMAGE_MAX_DIM:
            img.thumbnail(
                (EMBED_IMAGE_MAX_DIM, EMBED_IMAGE_MAX_DIM),
                Image.Resampling.LANCZOS,
            )
        return [text_blob, img]

    def _embed_batch(self, batch: list[Chunk]) -> list[list[float]]:
        # Rate-limit retry: backoff exceeds 60-sec window to avoid compounding
        from voyageai.error import RateLimitError

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                inputs = [self._build_input(c) for c in batch]
                result = self._client.multimodal_embed(
                    inputs=inputs,
                    model=self.model,
                    input_type="document",
                )
                return list(result.embeddings)
            except RateLimitError as e:
                if attempt == max_attempts:
                    raise
                wait = 65 * attempt  # 65s, 130s — Voyage rolling window-аас гарна
                logger.warning(
                    "[embed] rate-limited (attempt {}/{}). Sleeping {}s",
                    attempt, max_attempts, wait,
                )
                time.sleep(wait)
            except Exception:
                # бусад error: tenacity-байсан логикийг хадгална
                if attempt == max_attempts:
                    raise
                time.sleep(2 * attempt)

    def embed(self, chunks: list[Chunk]) -> list[Chunk]:
        last_call_t = 0.0
        for i in tqdm(range(0, len(chunks), VOYAGE_BATCH), desc="Voyage embed"):
            # Rate-limit throttle: 3 RPM (free tier) → batch tutamd 20+ sec
            elapsed = time.time() - last_call_t
            if elapsed < _MIN_INTERVAL_S:
                wait = _MIN_INTERVAL_S - elapsed
                logger.debug("[embed] sleeping {:.1f}s for rate-limit", wait)
                time.sleep(wait)

            batch = chunks[i : i + VOYAGE_BATCH]
            vectors = self._embed_batch(batch)
            last_call_t = time.time()
            for c, v in zip(batch, vectors):
                c.embedding = v
                c.embedding_dim = len(v)
        return chunks


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------
def save_chunks_jsonl(chunks: list[Chunk], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(c.model_dump_json(exclude_none=True) + "\n")
    logger.success("[chunks] {} → {}", len(chunks), path)


def load_chunks_jsonl(path: Path) -> list[Chunk]:
    if not path.exists():
        return []
    return [Chunk.model_validate_json(line) for line in path.read_text("utf-8").splitlines() if line]


def build_or_update_faiss(
    chunks: list[Chunk],
    index_dir: Path,
    *,
    video_id: str,
) -> Path:
    """Per-video FAISS index үүсгэнэ (later: merge across videos at search time)."""
    import faiss

    index_dir.mkdir(parents=True, exist_ok=True)
    embeddings = np.array(
        [c.embedding for c in chunks if c.embedding],
        dtype=np.float32,
    )
    if embeddings.size == 0:
        raise RuntimeError("No embeddings to index — did embed step run?")

    dim = embeddings.shape[1]
    faiss.normalize_L2(embeddings)
    index = faiss.IndexFlatIP(dim)  # cosine similarity via normalized inner product
    index.add(embeddings)

    idx_path = index_dir / f"{video_id}.faiss"
    meta_path = index_dir / f"{video_id}.meta.jsonl"
    faiss.write_index(index, str(idx_path))

    with meta_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            if not c.embedding:
                continue
            meta = {
                "chunk_id": c.chunk_id,
                "video_id": c.video_id,
                "video_title": c.video_title,
                "scene_id": c.scene_id,
                "start_s": c.start_s,
                "end_s": c.end_s,
                "frame_path": str(c.frame_path),
                "transcript_text": c.transcript_text,
                "frame_description": c.frame_description,
                "ocr_text": c.ocr_text,
            }
            f.write(json.dumps(meta, ensure_ascii=False) + "\n")

    logger.success("[faiss] dim={} n={} → {}", dim, len(chunks), idx_path)
    return idx_path
