"""scene_extractor.py — PySceneDetect ашиглан видеог "scene"-үүдэд хувааж,
scene тус бүрд төвийн frame-ийг JPG болгож хадгална.

Output:
    - <work_dir>/frames/scene_0001_<midpoint>.jpg
    - Returns: list[Scene]
"""
from __future__ import annotations

from pathlib import Path

from loguru import logger

from .config import IngestSettings
from .models import Scene, VideoAsset, fmt_ts


def extract_scenes(
    asset: VideoAsset,
    settings: IngestSettings,
    *,
    force: bool = False,
) -> list[Scene]:
    frames_dir = asset.work_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    # Resume — frame файлууд аль хэдийн байгаа эсэх
    existing = sorted(frames_dir.glob("scene_*.jpg"))
    if existing and not force:
        scenes = _scenes_from_existing(existing)
        logger.info(
            "[skip] {} scenes already extracted in {}",
            len(scenes), frames_dir,
        )
        return scenes

    # PySceneDetect
    from scenedetect import ContentDetector, SceneManager, open_video
    from scenedetect.scene_manager import save_images

    logger.info(
        "[scenedetect] threshold={} max={} → {}",
        settings.scene_threshold, settings.max_frames_per_video, asset.mp4_path,
    )

    video = open_video(str(asset.mp4_path))
    sm = SceneManager()
    sm.add_detector(ContentDetector(threshold=settings.scene_threshold))
    sm.detect_scenes(video, show_progress=True)
    scene_list = sm.get_scene_list()

    if not scene_list:
        # No scene cut detected → degrade to fixed-interval fallback
        logger.warning("Scene detection returned 0 scenes — falling back to interval sampling.")
        return _fallback_interval_frames(asset, settings, frames_dir)

    # Adaptive sampling: видео урт байх юм бол threshold-ыг өсгөж frames цөөрүүлнэ
    if len(scene_list) > settings.max_frames_per_video:
        step = len(scene_list) / settings.max_frames_per_video
        scene_list = [scene_list[int(i * step)] for i in range(settings.max_frames_per_video)]
        logger.info("Down-sampled to {} scenes (cap)", len(scene_list))

    # ★ Save middle frame of each scene
    # КРИТИК: ${...} syntax заавал хэрэглэх — `$SCENE_NUMBER_` гэх мэт
    # `_`-аар үргэлжлэх placeholder-ийг Template parser буруу ялгадаг
    save_images(
        scene_list=scene_list,
        video=video,
        num_images=1,
        frame_margin=1,
        image_extension="jpg",
        encoder_param=85,
        image_name_template="scene-${SCENE_NUMBER}-${IMAGE_NUMBER}",
        output_dir=str(frames_dir),
        show_progress=True,
    )

    scenes: list[Scene] = []
    for i, (start_tc, end_tc) in enumerate(scene_list, start=1):
        start_s = start_tc.get_seconds()
        end_s = end_tc.get_seconds()
        # PySceneDetect default zero-pad: scene-001-01.jpg, эсвэл scene-1-1.jpg
        candidates = sorted(frames_dir.glob(f"scene-{i}-*.jpg")) \
                     + sorted(frames_dir.glob(f"scene-{i:03d}-*.jpg"))
        if not candidates:
            logger.warning("Frame missing for scene {}", i)
            continue
        # Rename to canonical pattern with timestamp
        target = frames_dir / f"scene_{i:04d}_t{int(start_s):05d}s.jpg"
        if candidates[0] != target:
            candidates[0].rename(target)
        scenes.append(Scene(
            scene_id=i,
            start_s=start_s,
            end_s=end_s,
            frame_path=target,
        ))

    logger.success(
        "[scenedetect] {} scenes extracted, total span {} → {}",
        len(scenes), fmt_ts(scenes[0].start_s) if scenes else "?",
        fmt_ts(scenes[-1].end_s) if scenes else "?",
    )
    return scenes


def _fallback_interval_frames(
    asset: VideoAsset,
    settings: IngestSettings,
    frames_dir: Path,
    interval_s: float = 30.0,
) -> list[Scene]:
    """Scene cut детект хийгдээгүй (talking-head видео) тохиолдолд интервалаар авна."""
    import cv2

    cap = cv2.VideoCapture(str(asset.mp4_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps if fps else asset.duration_s

    n = min(settings.max_frames_per_video, max(1, int(duration / interval_s)))
    timestamps = [duration * (i + 0.5) / n for i in range(n)]

    scenes: list[Scene] = []
    for i, ts in enumerate(timestamps, start=1):
        cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        out_path = frames_dir / f"scene_{i:04d}_t{int(ts):05d}s.jpg"
        cv2.imwrite(str(out_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        # Define the "scene" as a window around the sampled timestamp
        half = interval_s / 2
        scenes.append(Scene(
            scene_id=i,
            start_s=max(0, ts - half),
            end_s=min(duration, ts + half),
            frame_path=out_path,
        ))
    cap.release()
    logger.success("[fallback] {} interval-sampled frames", len(scenes))
    return scenes


def _scenes_from_existing(jpg_files: list[Path]) -> list[Scene]:
    """Хуучин cache-аас Scene объектуудыг сэргээх (resume)."""
    import re
    scenes: list[Scene] = []
    pat = re.compile(r"scene_(\d+)_t(\d+)s\.jpg$")
    for p in jpg_files:
        m = pat.search(p.name)
        if not m:
            continue
        sid = int(m.group(1))
        start_s = float(m.group(2))
        scenes.append(Scene(
            scene_id=sid,
            start_s=start_s,
            end_s=start_s + 1.0,  # placeholder — real range lost on resume
            frame_path=p,
        ))
    return scenes
