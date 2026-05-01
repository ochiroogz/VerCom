"""pipeline.py — Бүх ingestion алхмуудыг нэгтгэсэн orchestrator.

CLI:
    python -m scripts.ingest_video.pipeline ingest URL1 URL2 URL3 URL4 URL5
    python -m scripts.ingest_video.pipeline ingest --urls-file urls.txt
    python -m scripts.ingest_video.pipeline ingest --skip-vision --skip-embed URL

Resumable: алхам бүр <work_dir>/.steps/<step>.json маркер бичнэ. Хоёр дахь
удаа run хийхэд аль хэдийн дууссан алхмуудыг skip хийнэ.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from loguru import logger
from rich.console import Console
from rich.table import Table

from .chunker import align_chunks
from .config import IngestSettings, get_settings
from .downloader import download
from .embedder import VoyageEmbedder, build_or_update_faiss, save_chunks_jsonl
from .models import Chunk, StepStatus, TranscriptResult, VideoAsset
from .scene_extractor import extract_scenes
from .summarizer import summarize_video
from .transcriber import _load_transcript
from .vision_describer import describe_frames


# ---------------------------------------------------------------------------
# Subprocess wrapper: Whisper-ийг CUDA isolation-тойгоор ажиллуулна
# ---------------------------------------------------------------------------
def _transcribe_via_subprocess(asset: VideoAsset) -> TranscriptResult:
    """Whisper-ийг тусдаа Python процесст ажиллуулж CUDA cleanup crash-аас
    parent pipeline-ийг хамгаална.

    КРИТИК: Subprocess нь transcript.json-г бичсэний дараа Windows-ийн
    STATUS_STACK_BUFFER_OVERRUN-аар крах хийсэн ч parent нь үргэлжилнэ —
    гол зүйл бол JSON disk дээр амжилттай бичигдсэн эсэх.
    """
    json_path = asset.work_dir / "transcript.json"

    if json_path.exists():
        logger.info("[skip] transcript exists: {}", json_path)
        return _load_transcript(json_path)

    asset_meta_path = asset.work_dir / "_asset_for_transcribe.json"
    asset_meta_path.write_text(asset.model_dump_json(), encoding="utf-8")

    cmd = [
        sys.executable, "-m", "scripts.ingest_video.transcriber",
        str(asset_meta_path),
    ]
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }

    logger.info("[whisper] starting subprocess (CUDA-isolated)")
    proc = subprocess.run(
        cmd,
        env=env,
        cwd=str(Path.cwd()),
    )

    # CRITICAL exit-code-аас үл хамаарч transcript.json үүссэн эсэхийг шалгана
    if json_path.exists():
        if proc.returncode != 0:
            logger.warning(
                "[whisper] subprocess exit={} (likely CUDA cleanup crash) but "
                "transcript.json saved → continuing",
                proc.returncode,
            )
        try:
            asset_meta_path.unlink()
        except Exception:
            pass
        return _load_transcript(json_path)

    raise RuntimeError(
        f"Transcribe subprocess failed (exit={proc.returncode}) and no "
        f"transcript.json was written"
    )

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


# ---------------------------------------------------------------------------
# Step marker helpers (resumable)
# ---------------------------------------------------------------------------
def _marker_path(work_dir: Path, step: str) -> Path:
    d = work_dir / ".steps"
    d.mkdir(exist_ok=True)
    return d / f"{step}.json"


def _step_done(work_dir: Path, step: str) -> bool:
    p = _marker_path(work_dir, step)
    if not p.exists():
        return False
    try:
        data = json.loads(p.read_text("utf-8"))
        return data.get("status") == "ok"
    except Exception:
        return False


def _mark_step(
    work_dir: Path,
    step: str,
    *,
    status: str,
    duration_s: float,
    detail: Optional[dict] = None,
) -> None:
    s = StepStatus(
        step=step,
        status=status,
        finished_at=datetime.utcnow(),
        duration_s=duration_s,
        detail=detail or {},
    )
    _marker_path(work_dir, step).write_text(
        s.model_dump_json(indent=2), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Per-video pipeline
# ---------------------------------------------------------------------------
def process_url(
    url: str,
    settings: IngestSettings,
    *,
    skip_vision: bool = False,
    skip_embed: bool = False,
    skip_summary: bool = False,
    force: bool = False,
) -> dict:
    report: dict = {"url": url, "ok": False, "errors": []}

    try:
        # ---- Step 1: Download ----
        t0 = time.time()
        asset: VideoAsset = download(url, settings.data_dir)
        report["video_id"] = asset.video_id
        report["title"] = asset.title
        report["work_dir"] = str(asset.work_dir)
        _mark_step(asset.work_dir, "download", status="ok",
                   duration_s=time.time() - t0,
                   detail={"duration_video_s": asset.duration_s})

        # ---- Step 2: Whisper (subprocess isolation) ----
        t0 = time.time()
        transcript = _transcribe_via_subprocess(asset)
        _mark_step(asset.work_dir, "transcribe", status="ok",
                   duration_s=time.time() - t0,
                   detail={"segments": len(transcript.segments)})

        # ---- Step 3: Scene extraction ----
        t0 = time.time()
        scenes = extract_scenes(asset, settings, force=force)
        _mark_step(asset.work_dir, "scenes", status="ok",
                   duration_s=time.time() - t0,
                   detail={"n_scenes": len(scenes)})

        # ---- Step 4: Vision (Claude) ----
        if skip_vision:
            descriptions = []
            logger.warning("[skip-vision] Vision step disabled by flag.")
        else:
            t0 = time.time()
            descriptions = describe_frames(scenes, settings, asset.work_dir, force=force)
            _mark_step(asset.work_dir, "vision", status="ok",
                       duration_s=time.time() - t0,
                       detail={"n_descriptions": len(descriptions)})

        # ---- Step 5: Chunk align ----
        t0 = time.time()
        chunks: list[Chunk] = align_chunks(asset, transcript, scenes, descriptions)
        _mark_step(asset.work_dir, "chunk", status="ok",
                   duration_s=time.time() - t0,
                   detail={"n_chunks": len(chunks)})

        # ---- Step 6: Voyage embedding ----
        if skip_embed:
            logger.warning("[skip-embed] Embedding step disabled.")
        else:
            t0 = time.time()
            embedder = VoyageEmbedder(settings)
            chunks = embedder.embed(chunks)
            chunks_path = asset.work_dir / "chunks.jsonl"
            save_chunks_jsonl(chunks, chunks_path)

            index_dir = settings.output_dir / "_index"
            faiss_path = build_or_update_faiss(chunks, index_dir, video_id=asset.video_id)
            _mark_step(asset.work_dir, "embed", status="ok",
                       duration_s=time.time() - t0,
                       detail={"chunks_path": str(chunks_path),
                               "faiss_path": str(faiss_path)})

        # ---- Step 7: Summary ----
        if not skip_summary:
            t0 = time.time()
            summary_path = summarize_video(asset, transcript, descriptions,
                                           chunks, settings, force=force)
            _mark_step(asset.work_dir, "summary", status="ok",
                       duration_s=time.time() - t0,
                       detail={"summary_path": str(summary_path)})

        # ---- Symlink/copy summary into central knowledge dir ----
        try:
            kb_link = settings.output_dir / f"{asset.video_id}__{_safe(asset.title)}.md"
            summary_md = (asset.work_dir / "SUMMARY.md")
            if summary_md.exists():
                kb_link.write_text(summary_md.read_text("utf-8"), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            logger.warning("KB copy алдаа: {}", e)

        report["ok"] = True
        report["n_scenes"] = len(scenes)
        report["n_chunks"] = len(chunks) if not skip_embed else len(scenes)
        report["transcript_segments"] = len(transcript.segments)
        return report

    except Exception as exc:  # noqa: BLE001
        logger.exception("[FAIL] {}: {}", url, exc)
        report["errors"].append(str(exc))
        report["traceback"] = traceback.format_exc(limit=5)
        return report


def _safe(text: str, max_len: int = 50) -> str:
    import re
    text = re.sub(r"[^\w가-힣\- ]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "_", text).strip("_")[:max_len] or "video"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
@app.command()
def ingest(
    urls: list[str] = typer.Argument(None, help="YouTube URLs"),
    urls_file: Optional[Path] = typer.Option(None, "--urls-file", help="Newline-separated file of URLs"),
    skip_vision: bool = typer.Option(False, "--skip-vision", help="Vision skip (no Claude calls)"),
    skip_embed: bool = typer.Option(False, "--skip-embed", help="Voyage embedding skip"),
    skip_summary: bool = typer.Option(False, "--skip-summary"),
    force: bool = typer.Option(False, "--force", help="Cache-уудыг үл хайхран дахин ажиллуулах"),
) -> None:
    """5 видеог нэг командаар ingest хийх."""
    from .config import get_settings as _gs
    settings = _gs()

    all_urls: list[str] = list(urls or [])
    if urls_file:
        all_urls.extend(
            line.strip() for line in urls_file.read_text("utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    if not all_urls:
        console.print("[red]Хамгийн багадаа нэг URL өгнө үү.[/red]")
        raise typer.Exit(2)

    # Cost estimate (vision only, frame count guess)
    if not skip_vision and not settings.anthropic_api_key:
        console.print("[red]ANTHROPIC_API_KEY алга. .env-д нэмнэ үү (эсвэл --skip-vision).[/red]")
        raise typer.Exit(2)
    if not skip_embed and not settings.voyage_api_key:
        console.print("[red]VOYAGE_API_KEY алга (эсвэл --skip-embed).[/red]")
        raise typer.Exit(2)

    console.rule(f"[bold green]VerCom Video Ingest — {len(all_urls)} video(s)")
    if not skip_vision:
        est_frames = len(all_urls) * min(settings.max_frames_per_video, 200)
        cost = settings.estimate_vision_cost(est_frames)
        console.print(
            f"[yellow]Estimated Claude Vision cost (worst-case ~{est_frames} frames): "
            f"~${cost:.2f}[/yellow]"
        )

    reports: list[dict] = []
    for i, url in enumerate(all_urls, start=1):
        console.rule(f"[cyan]({i}/{len(all_urls)}) {url}")
        rep = process_url(
            url, settings,
            skip_vision=skip_vision,
            skip_embed=skip_embed,
            skip_summary=skip_summary,
            force=force,
        )
        reports.append(rep)

    # Final report
    table = Table(title="Ingestion Report", show_lines=True)
    table.add_column("#", justify="right")
    table.add_column("Title", overflow="fold")
    table.add_column("Status")
    table.add_column("Scenes", justify="right")
    table.add_column("Chunks", justify="right")
    table.add_column("Errors", overflow="fold")
    for i, r in enumerate(reports, 1):
        table.add_row(
            str(i),
            r.get("title", r["url"])[:60],
            "[green]OK[/green]" if r["ok"] else "[red]FAIL[/red]",
            str(r.get("n_scenes", "")),
            str(r.get("n_chunks", "")),
            ", ".join(r.get("errors", []))[:120],
        )
    console.print(table)

    n_ok = sum(1 for r in reports if r["ok"])
    console.print(
        f"\n[bold]{n_ok}/{len(reports)} ✅[/bold] | "
        f"Knowledge dir: {settings.output_dir}"
    )
    raise typer.Exit(0 if n_ok == len(reports) else 1)


@app.command()
def status(
    work_dir: Optional[Path] = typer.Argument(None, help="Single video work_dir to inspect"),
) -> None:
    """`<work_dir>/.steps/`-аас алхам тус бүрийн статусыг харах."""
    settings = get_settings()
    if work_dir is None:
        # List all
        roots = sorted(settings.data_dir.glob("*/"))
        for r in roots:
            steps_dir = r / ".steps"
            if not steps_dir.exists():
                continue
            console.print(f"\n[bold]{r.name}[/bold]")
            for step_file in sorted(steps_dir.glob("*.json")):
                try:
                    data = json.loads(step_file.read_text("utf-8"))
                    console.print(
                        f"  - {step_file.stem}: {data['status']} "
                        f"({data['duration_s']:.1f}s)"
                    )
                except Exception:
                    pass
    else:
        for step_file in sorted((work_dir / ".steps").glob("*.json")):
            console.print(step_file.read_text("utf-8"))


def _force_utf8_stdio() -> None:
    """Windows cp949/cp1252 console-ийн encode error-ыг тойруулах."""
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


if __name__ == "__main__":
    _force_utf8_stdio()
    from .config import get_settings as _gs
    settings = _gs()
    logger.remove()
    logger.add(sys.stderr, level="INFO",
               format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}")
    app()
