import subprocess
import math
from pathlib import Path

def extract_audio(video_path: Path, output_dir: Path, format: str = "wav") -> Path | None:
    video_path = Path(video_path)
    if not video_path.exists():
        return None
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{video_path.stem}.{format}"
    codec = "pcm_s16le" if format == "wav" else "libmp3lame"
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", codec,
        str(output_file), "-y",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            return None
        return output_file
    except subprocess.TimeoutExpired:
        return None

def extract_audio_chunked(video_path: Path, output_dir: Path, chunk_minutes: int = 20, format: str = "mp3") -> list[Path]:
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    duration = _get_duration(video_path)
    if duration is None or duration <= 0:
        full = extract_audio(video_path, output_dir, format=format)
        return [full] if full else []
    chunk_secs = chunk_minutes * 60
    num_chunks = math.ceil(duration / chunk_secs)
    codec = "pcm_s16le" if format == "wav" else "libmp3lame"
    chunks = []
    for i in range(num_chunks):
        start = i * chunk_secs
        output_file = output_dir / f"{video_path.stem}_chunk_{i:03d}.{format}"
        cmd = [
            "ffmpeg", "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", codec,
            "-ss", str(start), "-t", str(chunk_secs),
            str(output_file), "-y",
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode == 0 and output_file.exists():
                chunks.append(output_file)
        except subprocess.TimeoutExpired:
            continue
    return chunks

def _get_duration(video_path: Path) -> float | None:
    import json
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(video_path)],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
        return float(data.get("format", {}).get("duration", 0))
    except (subprocess.TimeoutExpired, ValueError, KeyError):
        return None
