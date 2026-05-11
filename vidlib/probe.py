import json
import subprocess
from pathlib import Path

def probe_file(path: Path) -> dict | None:
    path = Path(path)
    if not path.exists():
        return None
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None

    video_stream = None
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            video_stream = stream
            break

    fmt = data.get("format", {})
    duration = float(fmt.get("duration", 0))
    creation_time = fmt.get("tags", {}).get("creation_time")

    return {
        "duration_secs": round(duration, 2),
        "width": int(video_stream["width"]) if video_stream else None,
        "height": int(video_stream["height"]) if video_stream else None,
        "codec": video_stream.get("codec_name") if video_stream else None,
        "filesize": path.stat().st_size,
        "creation_time": creation_time,
    }
