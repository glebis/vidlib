import json

def format_response(command: str, data: dict | list, warnings: list[str] | None = None) -> str:
    return json.dumps({"status": "ok", "command": command, "data": data, "warnings": warnings or []}, indent=2, default=str)

def format_error(command: str, error: str) -> str:
    return json.dumps({"status": "error", "command": command, "error": error, "data": None}, indent=2)

def _human_size(n: int | None) -> str:
    if n is None:
        return "—"
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"

def _human_duration(secs: float | None) -> str:
    if secs is None:
        return "—"
    m, s = divmod(int(secs), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def format_table(videos: list[dict]) -> str:
    if not videos:
        return "No videos found."
    header = f"{'ID':>4}  {'Filename':<45}  {'Type':<12}  {'Date':<10}  {'Duration':>8}  {'Size':>8}"
    sep = "-" * len(header)
    lines = [header, sep]
    for v in videos:
        lines.append(
            f"{v.get('id', ''):>4}  {v.get('filename', ''):<45}  {v.get('type', ''):<12}  "
            f"{v.get('date', ''):<10}  {_human_duration(v.get('duration_secs')):>8}  "
            f"{_human_size(v.get('filesize')):>8}"
        )
    return "\n".join(lines)
