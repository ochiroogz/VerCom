"""search.py — Бүх видеоны knowledge base дотор semantic search хийх CLI.

Usage:
    python -m scripts.ingest_video.search "사입삼촌 픽업 시간"
    python -m scripts.ingest_video.search "Stage 1 → Stage 2 transition" --top 8
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import numpy as np
import typer
from loguru import logger
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from .config import get_settings
from .models import fmt_ts

app = typer.Typer(add_completion=False)
console = Console()


def _load_all_indexes(index_dir: Path) -> tuple[list, list[dict]]:
    """index_dir доорх бүх .faiss + .meta.jsonl уншиж нэгтгэнэ."""
    import faiss

    indexes = []
    metas: list[dict] = []
    faiss_files = sorted(index_dir.glob("*.faiss"))
    if not faiss_files:
        return [], []

    for fpath in faiss_files:
        idx = faiss.read_index(str(fpath))
        meta_path = fpath.with_suffix(".meta.jsonl")
        if not meta_path.exists():
            logger.warning("metadata алга: {}", meta_path)
            continue
        per_video_metas = [
            json.loads(line) for line in meta_path.read_text("utf-8").splitlines()
            if line.strip()
        ]
        # Track which embeddings belong to which faiss index
        indexes.append((idx, len(metas), len(metas) + len(per_video_metas)))
        metas.extend(per_video_metas)

    return indexes, metas


def _embed_query(text: str, settings) -> np.ndarray:
    """Voyage Multimodal-3 нь text-only query-г бас дэмждэг.

    Voyage SDK input format: list of lists, элемент бүр str эсвэл PIL.Image
    """
    import voyageai

    if not settings.voyage_api_key:
        raise RuntimeError("VOYAGE_API_KEY алга.")
    client = voyageai.Client(api_key=settings.voyage_api_key)
    result = client.multimodal_embed(
        inputs=[[text]],
        model=settings.embed_model,
        input_type="query",
    )
    vec = np.array(result.embeddings[0], dtype=np.float32)
    # L2 normalize for cosine sim via inner product
    n = np.linalg.norm(vec)
    if n > 0:
        vec = vec / n
    return vec.reshape(1, -1)


@app.command()
def search(
    query: str = typer.Argument(..., help="Хайх Korean эсвэл Mongolian текст"),
    top: int = typer.Option(5, "--top", "-k"),
    show_full: bool = typer.Option(False, "--full", help="Бүтэн transcript_text-ийг харуулах"),
) -> None:
    settings = get_settings()
    index_dir = settings.output_dir / "_index"

    indexes, metas = _load_all_indexes(index_dir)
    if not metas:
        console.print(f"[red]Индекс олдсонгүй: {index_dir}[/red]")
        console.print("Эхлээд `python -m scripts.ingest_video.pipeline ingest <urls>`-аар ingest хийнэ үү.")
        raise typer.Exit(1)

    console.print(f"[dim]Loaded {len(metas)} chunks across {len(indexes)} videos.[/dim]\n")

    qv = _embed_query(query, settings)

    # Search across each per-video index, gather global top-k
    candidates: list[tuple[float, dict]] = []
    for idx, start, _end in indexes:
        D, I = idx.search(qv, min(top, idx.ntotal))
        for score, local_i in zip(D[0], I[0]):
            if local_i < 0:
                continue
            global_i = start + int(local_i)
            candidates.append((float(score), metas[global_i]))

    candidates.sort(key=lambda x: -x[0])
    top_results = candidates[:top]

    console.rule(f"[bold green]Top {len(top_results)} результат — {query!r}")
    for rank, (score, m) in enumerate(top_results, start=1):
        ts = fmt_ts(float(m["start_s"]))
        title = m.get("video_title", m.get("video_id", "?"))
        body = (
            f"**Score:** {score:.3f}  •  **Video:** {title}  •  **At:** `{ts}`\n\n"
            f"**🎤 Audio:** {m.get('transcript_text', '')[:300]}{'…' if len(m.get('transcript_text', '')) > 300 and not show_full else ''}\n\n"
            f"**🖼  Frame:** {m.get('frame_description', '')[:200]}\n\n"
        )
        if m.get("ocr_text"):
            body += f"**📋 OCR:** {m['ocr_text'][:200]}\n\n"
        body += f"**Frame file:** `{m.get('frame_path', '?')}`"

        console.print(Panel(Markdown(body), title=f"#{rank}", border_style="cyan"))


if __name__ == "__main__":
    app()
