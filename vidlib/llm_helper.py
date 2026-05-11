import json
import subprocess
import re
from pathlib import Path
from vidlib.naming import sanitize_slug

def _run_llm(prompt: str) -> str | None:
    try:
        result = subprocess.run(
            ["llm", "-s", prompt],
            capture_output=True, text=True, timeout=30,
            stdin=subprocess.DEVNULL,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None

def _stem_to_slug(stem: str) -> str:
    """Convert a raw filename stem to a slug, replacing underscores and spaces with dashes."""
    stem = stem.replace("_", "-").replace(" ", "-")
    return sanitize_slug(stem)

def suggest_type_and_slug(original_filename: str, metadata: dict) -> dict:
    prompt = (
        "You are a video librarian. Given a filename and metadata, respond with ONLY a JSON object "
        '{"type": "<type>", "slug": "<slug>"}. '
        "Type must be one of: reel, demo, meeting, talk, tutorial, personal, interview, instruction. "
        "Slug must be 2-5 words in kebab-case describing the content. "
        f"Filename: {original_filename} "
        f"Duration: {metadata.get('duration_secs', 'unknown')}s "
        f"Resolution: {metadata.get('width', '?')}x{metadata.get('height', '?')}"
    )
    raw = _run_llm(prompt)
    if not raw:
        stem = Path(original_filename).stem
        return {"type": None, "slug": _stem_to_slug(stem)}
    try:
        m = re.search(r"\{[^}]+\}", raw)
        if not m:
            stem = Path(original_filename).stem
            return {"type": None, "slug": _stem_to_slug(stem)}
        data = json.loads(m.group())
        return {
            "type": data.get("type"),
            "slug": sanitize_slug(data.get("slug", Path(original_filename).stem)),
        }
    except (json.JSONDecodeError, KeyError):
        stem = Path(original_filename).stem
        return {"type": None, "slug": _stem_to_slug(stem)}

def generate_description(transcript: str | None = None, filename: str | None = None, metadata: dict | None = None) -> str | None:
    if transcript:
        text = transcript[:2000]
        prompt = f"Summarize this video transcript in 1-2 sentences:\n\n{text}"
    elif filename:
        prompt = f"Describe what this video might contain in 1 sentence based on: filename={filename}, metadata={metadata or {}}"
    else:
        return None
    return _run_llm(prompt)
