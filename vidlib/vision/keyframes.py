import math
import subprocess
import json
import re
from pathlib import Path

def compute_target_frames(duration_secs: float) -> int:
    raw = round(duration_secs ** 0.35 * 7.0)
    return max(8, min(raw, 128))

def extract_keyframes(video_path: Path, output_dir: Path, max_frames: int | None = None) -> list[Path]:
    video_path = Path(video_path)
    if not video_path.exists():
        return []
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    duration = _get_duration(video_path)
    if duration is None or duration <= 0:
        return _uniform_extract(video_path, output_dir, 8)
    target = max_frames or compute_target_frames(duration)
    scene_frames = _scene_change_extract(video_path, output_dir, target)
    if len(scene_frames) >= target:
        scene_frames = _subsample_by_spread(scene_frames, target)
    elif len(scene_frames) < target:
        uniform = _uniform_extract(video_path, output_dir, target, existing=scene_frames)
        scene_frames = sorted(set(scene_frames + uniform), key=lambda p: _timestamp_from_name(p))
    scene_frames = [f for f in scene_frames if not _is_black_frame(f)]
    scene_frames = _perceptual_dedupe(scene_frames)
    if len(scene_frames) > target:
        scene_frames = _subsample_by_spread(scene_frames, target)
    return scene_frames

def _scene_change_extract(video_path: Path, output_dir: Path, target: int) -> list[Path]:
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", "select='gt(scene,0.3)',showinfo",
        "-vsync", "vfr",
        "-frames:v", str(target * 3),
        str(output_dir / "scene_%04d.jpg"), "-y",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return []
    frames = sorted(output_dir.glob("scene_*.jpg"))
    timestamps = re.findall(r"pts_time:(\d+\.?\d*)", result.stderr)
    renamed = []
    for i, frame in enumerate(frames):
        ts = float(timestamps[i]) if i < len(timestamps) else float(i)
        new_name = f"frame_{i:04d}_{ts:.1f}s.jpg"
        new_path = output_dir / new_name
        frame.rename(new_path)
        renamed.append(new_path)
    return renamed

def _uniform_extract(video_path: Path, output_dir: Path, count: int, existing: list[Path] | None = None) -> list[Path]:
    duration = _get_duration(video_path) or 1.0
    interval = duration / count
    existing_ts = {_timestamp_from_name(f) for f in (existing or [])}
    frames = []
    offset = len(existing or [])
    for i in range(count):
        ts = i * interval
        rounded = round(ts, 1)
        if any(abs(rounded - ets) < interval * 0.3 for ets in existing_ts):
            continue
        out_file = output_dir / f"frame_{offset + i:04d}_{rounded:.1f}s.jpg"
        cmd = ["ffmpeg", "-ss", str(ts), "-i", str(video_path), "-vframes", "1", "-q:v", "3", str(out_file), "-y"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=30)
            if r.returncode == 0 and out_file.exists():
                frames.append(out_file)
        except subprocess.TimeoutExpired:
            continue
    return frames

def _is_black_frame(path: Path, threshold: float = 0.05) -> bool:
    try:
        from PIL import Image
        img = Image.open(path).convert("L")
        pixels = list(img.getdata())
        avg = sum(pixels) / len(pixels) if pixels else 0
        return avg / 255.0 < threshold
    except Exception:
        return False

def _perceptual_dedupe(frames: list[Path], threshold: int = 5) -> list[Path]:
    if len(frames) <= 1:
        return frames
    try:
        from PIL import Image
    except ImportError:
        return frames
    def avg_hash(path: Path) -> int:
        img = Image.open(path).convert("L").resize((8, 8))
        pixels = list(img.getdata())
        avg = sum(pixels) / len(pixels)
        return sum(1 << i for i, p in enumerate(pixels) if p > avg)
    result = [frames[0]]
    prev_hash = avg_hash(frames[0])
    for frame in frames[1:]:
        h = avg_hash(frame)
        diff = bin(h ^ prev_hash).count("1")
        if diff > threshold:
            result.append(frame)
            prev_hash = h
    return result

def _subsample_by_spread(frames: list[Path], target: int) -> list[Path]:
    if len(frames) <= target:
        return frames
    step = len(frames) / target
    return [frames[int(i * step)] for i in range(target)]

def _timestamp_from_name(path: Path) -> float:
    m = re.search(r"_(\d+\.?\d*)s\.jpg$", path.name)
    return float(m.group(1)) if m else 0.0

def _get_duration(video_path: Path) -> float | None:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(video_path)],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
        return float(data.get("format", {}).get("duration", 0))
    except (subprocess.TimeoutExpired, ValueError):
        return None
