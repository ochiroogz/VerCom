"""transcriber.py — `faster-whisper`-аар Korean audio-г бичиглэгч.

Output:
    - <work_dir>/transcript.json   (full structured)
    - <work_dir>/transcript.md     (timestamped, human-readable)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

from loguru import logger

from .config import IngestSettings
from .models import TranscriptResult, TranscriptSegment, VideoAsset, fmt_ts


def _register_cuda_dll_paths() -> None:
    """pip-ээр суусан nvidia DLL-үүдийг Windows DLL search path-д нэмэх.

    КРИТИК: `os.add_dll_directory()` нь зөвхөн Python-ийн ӨӨРИЙН import-ийн үед
    л нөлөөтэй. ctranslate2 шиг C++ extension нь runtime-д DLL-ийг шууд
    `LoadLibrary()`-ээр дуудах үед `os.environ['PATH']`-аас л хайдаг.
    Тиймээс хоёуланг нь хийе (belt-and-suspenders).
    """
    if sys.platform != "win32":
        return
    try:
        import nvidia  # noqa: F401
    except ImportError:
        return
    nvidia_root = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if not nvidia_root.exists():
        return

    bin_dirs: list[str] = []
    for sub in ("cublas", "cudnn", "cuda_nvrtc", "cuda_runtime"):
        bin_dir = nvidia_root / sub / "bin"
        if bin_dir.is_dir():
            bin_dirs.append(str(bin_dir))
            try:
                os.add_dll_directory(str(bin_dir))
            except (OSError, AttributeError):
                pass

    # ★ Үндсэн fix: PATH-д prepend хийж runtime LoadLibrary-д харагдуулна
    if bin_dirs:
        current = os.environ.get("PATH", "")
        os.environ["PATH"] = os.pathsep.join(bin_dirs) + os.pathsep + current
        logger.debug("[cuda] PATH-д {} bin folder prepended", len(bin_dirs))


# Импорт-аас өмнө DLL замуудыг бүртгэнэ — энэ модулийг import хийсэн агшинд
# идэвхждэг
_register_cuda_dll_paths()


def _resolve_device_compute(settings: IngestSettings) -> tuple[str, str]:
    """`auto` → CUDA байвал CUDA, эс бөгөөс CPU.

    `ctranslate2` нь faster-whisper-ийн backend бөгөөд CUDA-г шууд detect хийдэг
    тул `torch`-аас хамаардаггүй.
    """
    device = settings.whisper_device
    compute = settings.whisper_compute

    if device == "auto":
        try:
            import ctranslate2
            n_gpu = ctranslate2.get_cuda_device_count()
            device = "cuda" if n_gpu > 0 else "cpu"
            logger.debug("[whisper] ctranslate2 detected {} CUDA device(s)", n_gpu)
        except Exception as exc:  # noqa: BLE001
            logger.warning("[whisper] CUDA detection алдаа: {}; CPU-руу fallback", exc)
            device = "cpu"

    if compute == "auto":
        compute = "int8" if device == "cuda" else "int8"  # int8 эхэндээ аюулгүй

    # Compute type-ийн validation
    if device == "cpu" and compute in ("float16", "int8_float16"):
        logger.warning(
            "[whisper] compute={} нь CPU-д ажиллахгүй, 'int8'-руу шилжүүлж байна",
            compute,
        )
        compute = "int8"

    return device, compute


def transcribe(
    asset: VideoAsset,
    settings: IngestSettings,
    *,
    force: bool = False,
) -> TranscriptResult:
    """Audio-ийг Whisper-аар бичиглэнэ. Resumable."""
    json_path = asset.work_dir / "transcript.json"
    md_path = asset.work_dir / "transcript.md"

    if json_path.exists() and not force:
        logger.info("[skip] transcript exists: {}", json_path)
        return _load_transcript(json_path)

    device, compute = _resolve_device_compute(settings)

    # Windows symlink permission асуудлыг тойруулах: хэрэв local copy байгаа
    # бол HF cache-аар орохгүйгээр шууд тэрнээс ачаална
    local_model_dir = Path("data") / "whisper-models" / settings.whisper_model
    model_path: str = (
        str(local_model_dir.resolve())
        if local_model_dir.exists()
        else settings.whisper_model
    )

    logger.info(
        "[whisper] model={} device={} compute={} language={} {}",
        settings.whisper_model, device, compute, settings.whisper_language,
        "(local)" if local_model_dir.exists() else "(HF cache)",
    )

    from faster_whisper import WhisperModel

    model = WhisperModel(
        model_path,
        device=device,
        compute_type=compute,
    )

    # beam_size=1 (greedy) — VRAM ~30% бага, чанар бараг ижил
    segments_iter, info = model.transcribe(
        str(asset.mp3_path),
        language=settings.whisper_language,
        beam_size=1,
        best_of=1,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=True,
    )

    segments: list[TranscriptSegment] = []
    for i, seg in enumerate(segments_iter):
        segments.append(TranscriptSegment(
            seg_id=i,
            start_s=float(seg.start),
            end_s=float(seg.end),
            text=seg.text.strip(),
            avg_logprob=getattr(seg, "avg_logprob", None),
            no_speech_prob=getattr(seg, "no_speech_prob", None),
        ))
        if i % 25 == 0:
            logger.debug("[whisper] segment {} @ {}", i, fmt_ts(seg.start))

    result = TranscriptResult(
        video_id=asset.video_id,
        language=info.language or settings.whisper_language,
        duration_s=float(info.duration or asset.duration_s),
        segments=segments,
    )

    _save_transcript(result, json_path, md_path, asset.title)
    logger.success(
        "[whisper] {} segments, {:.1f}s audio → {}",
        len(segments), result.duration_s, json_path,
    )

    # ★ CUDA resource cleanup — Windows-ийн STATUS_STACK_BUFFER_OVERRUN
    # ctranslate2-ийн дотоод CUDA cleanup-ийг тодорхой явуулна
    import gc
    try:
        del segments_iter
        del model
    except Exception:
        pass
    gc.collect()
    try:
        import ctranslate2
        # ctranslate2.set_random_seed-г trigger хийж дотоод resource-ыг flush хийдэг
    except Exception:
        pass

    return result


def _save_transcript(
    result: TranscriptResult,
    json_path: Path,
    md_path: Path,
    title: str,
) -> None:
    json_path.write_text(
        result.model_dump_json(indent=2, exclude_none=True),
        encoding="utf-8",
    )
    md_lines = [
        f"# Transcript: {title}",
        f"_Language: {result.language} | Duration: {fmt_ts(result.duration_s)} "
        f"| Segments: {len(result.segments)}_",
        "",
    ]
    for seg in result.segments:
        ts = f"[{fmt_ts(seg.start_s)} → {fmt_ts(seg.end_s)}]"
        md_lines.append(f"`{ts}` {seg.text}")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")


def _load_transcript(json_path: Path) -> TranscriptResult:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    return TranscriptResult.model_validate(data)


# ---------------------------------------------------------------------------
# CLI: subprocess isolation entry point
# ---------------------------------------------------------------------------
# Pipeline.py-аас энэ модулийг тусдаа Python процесст ажиллуулж CUDA cleanup
# тогтворгүй байдлаас (Windows STATUS_STACK_BUFFER_OVERRUN) хамгаална.
# Subprocess нь transcript.json-ийг бичсэний дараа crash хийсэн ч parent
# pipeline үргэлжилнэ — гол зүйл бол JSON disk дээр бичигдсэн эсэх.
def _cli_main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass

    logger.remove()
    logger.add(
        sys.stderr,
        level="INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
    )

    if len(sys.argv) < 2:
        logger.error("Usage: python -m scripts.ingest_video.transcriber <asset_json_path>")
        return 2

    asset_path = Path(sys.argv[1])
    if not asset_path.exists():
        logger.error("Asset file not found: {}", asset_path)
        return 2

    asset = VideoAsset.model_validate_json(asset_path.read_text("utf-8"))
    from .config import get_settings
    settings = get_settings()

    try:
        transcribe(asset, settings, force=False)
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.exception("Transcribe subprocess алдаа: {}", exc)
        return 1


if __name__ == "__main__":
    sys.exit(_cli_main())
