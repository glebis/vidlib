import base64
import json
import os
from pathlib import Path
import httpx
from vidlib.vision.base import VisionDescription, VISION_TYPES
from vidlib.transcribe.base import ModelStatus

DEFAULT_MODEL = "gemini-2.5-flash"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models"

PROMPT_TEMPLATE = """Analyze these video frames from a video.

{context}

Respond in JSON with these exact fields:
{{"summary": "1-3 sentence description of what this video shows and its purpose", "video_type": "one of: screen-recording, talking-head, presentation, meeting, demo, interview, b-roll, livestream, animation, document, unknown", "topics": ["topic1", "topic2", "topic3"], "people_description": "brief description of people visible, or 'none' if no people"}}"""


def default_model() -> str:
    return DEFAULT_MODEL


def check_runtime() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))


def check_model(model: str | None) -> ModelStatus:
    return ModelStatus(installed=True, path=None, size_bytes=None, name=model or DEFAULT_MODEL)


def describe(frames: list[Path], context: str, model: str | None = None) -> VisionDescription:
    model_name = model or DEFAULT_MODEL
    raw = _call_gemini(frames, PROMPT_TEMPLATE.format(context=context), model_name)
    video_type = raw.get("video_type", "unknown")
    if video_type not in VISION_TYPES:
        video_type = "unknown"
    return VisionDescription(
        summary=raw.get("summary", ""),
        video_type=video_type,
        topics=raw.get("topics", []),
        people_description=raw.get("people_description", "none"),
        backend=f"gemini:{model_name}",
        frames_sent=len(frames),
    )


def _call_gemini(frames: list[Path], prompt: str, model: str) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY not set")
    parts = []
    for f in frames:
        data = Path(f).read_bytes()
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data).decode("utf-8")}})
    parts.append({"text": prompt})
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    url = f"{API_URL}/{model}:generateContent"
    response = httpx.post(url, headers={"x-goog-api-key": api_key}, json=payload, timeout=120.0)
    response.raise_for_status()
    result = response.json()
    text = result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"summary": text, "video_type": "unknown", "topics": [], "people_description": "none"}
