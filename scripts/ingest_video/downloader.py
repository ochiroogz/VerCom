"""downloader.py — yt-dlp wrapper.

Видео + audio-г тус тусдаа татаж, дараагийн step-үүдэд бэлэн `VideoAsset`
буцаана. Татаж дууссан бол resume хийдэг (skip if exists).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from loguru import logger

from .models import VideoAsset


def _slugify(text: str, max_len: int = 60) -> str:
    """Korean/English mixed title → safe folder name."""
    text = re.sub(r"[^\w가-힣\- ]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "_", text).strip("_")
    return text[:max_len] or "video"


def _yt_dlp_info(url: str) -> dict[str, Any]:
    """Тэр видеоны metadata-г татахгүйгээр уншина."""
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def download(url: str, root_dir: Path) -> VideoAsset:
    """Видео + audio татаж VideoAsset буцаана.

    Args:
        url: YouTube (or any yt-dlp-supported) URL
        root_dir: `data/videos/` гэх мэт. Дотор нь `<video_id>__<slug>/` гарна.
    """
    import yt_dlp

    info = _yt_dlp_info(url)
    video_id: str = info["id"]
    title: str = info.get("title", video_id)
    duration_s: float = float(info.get("duration", 0) or 0)

    work_dir = root_dir / f"{video_id}__{_slugify(title)}"
    work_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = work_dir / "video.mp4"
    mp3_path = work_dir / "audio.mp3"

    # ----- Video -----
    if mp4_path.exists() and mp4_path.stat().st_size > 0:
        logger.info("[skip] video already downloaded: {}", mp4_path)
    else:
        logger.info("[download] video: {} ({}s)", title, duration_s)
        # ⚠️ КРИТИК: `bestaudio[ext=m4a]`-аар AAC-ийг л сонгож MP4-д хийнэ.
        # Хэрэв Opus-ийг ашиглавал ихэнх player decode чаддаггүй, MP4
        # container-д Opus албан ёсоор дэмжигдээгүй.
        ydl_opts_v = {
            "outtmpl": str(mp4_path.with_suffix(".%(ext)s")),
            "format": (
                "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/"
                "bestvideo[height<=720]+bestaudio[ext=m4a]/"
                "best[height<=720][ext=mp4]/best[ext=mp4]/best"
            ),
            "merge_output_format": "mp4",
            "quiet": False,
            "noprogress": False,
            # Хэрэв merge-ийн дараа audio Opus гарвал AAC-руу re-encode
            "postprocessors": [{
                "key": "FFmpegVideoRemuxer",
                "preferedformat": "mp4",
            }],
        }
        with yt_dlp.YoutubeDL(ydl_opts_v) as ydl:
            ydl.download([url])
        # yt-dlp may save with another extension; locate it
        if not mp4_path.exists():
            cand = next(work_dir.glob(f"video.*"), None)
            if cand and cand != mp4_path:
                cand.rename(mp4_path)

    # ----- Audio (mp3 for Whisper) -----
    if mp3_path.exists() and mp3_path.stat().st_size > 0:
        logger.info("[skip] audio already extracted: {}", mp3_path)
    else:
        logger.info("[download] audio (mp3) extraction…")
        ydl_opts_a = {
            "outtmpl": str(mp3_path.with_suffix(".%(ext)s")),
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
            "quiet": False,
            "noprogress": False,
        }
        with yt_dlp.YoutubeDL(ydl_opts_a) as ydl:
            ydl.download([url])

    asset = VideoAsset(
        video_id=video_id,
        title=title,
        url=url,
        duration_s=duration_s,
        mp4_path=mp4_path,
        mp3_path=mp3_path,
        work_dir=work_dir,
        uploader=info.get("uploader"),
        upload_date=info.get("upload_date"),
    )
    logger.success("Downloaded: {} → {}", title, work_dir)
    return asset
