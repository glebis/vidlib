import base64
import json
from pathlib import Path
import httpx
from vidlib.vision.base import VisionDescription, VISION_TYPES
from vidlib.transcribe.base import ModelStatus

DEFAULT_MODEL = "qwen2.5vl:3b"
DEFAULT_HOST = "http://localhost:11434"

PROMPT_TEMPLATE = """Analyze these video frames from a video.

{context}

Respond in JSON with these exact fields:
{{"summary": "1-3 sentence description of what this video shows and its purpose", "video_type": "one of: screen-recording, talking-head, presentation, meeting, demo, interview, b-roll, livestream, animation, document, unknown", "topics": ["topic1", "topic2", "topic3"], "people_description": "brief description of people visible, or 'none' if no people"}}"""


def default_model() -> str:
    return DEFAULT_MODEL


def check_runtime(host: str = DEFAULT_HOST) -> bool:
    try:
        r = httpx.get(f"{host}/", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def check_model(model: str | None, host: str = DEFAULT_HOST) -> ModelStatus:
    name = model or DEFAULT_MODEL
    models = _list_ollama_models(host)
    installed = any(name in m for m in models)
    return ModelStatus(installed=installed, path=None, size_bytes=None, name=name)


def describe(frames: list[Path], context: str, model: str | None = None, host: str = DEFAULT_HOST) -> VisionDescription:
    model_name = model or DEFAULT_MODEL
    prompt = PROMPT_TEMPLATE.format(context=context)
    raw = _call_ollama(frames, prompt, model_name, host)
    video_type = raw.get("video_type", "unknown")
    if video_type not in VISION_TYPES:
        video_type = "unknown"
    return VisionDescription(
        summary=raw.get("summary", ""),
        video_type=video_type,
        topics=raw.get("topics", []),
        people_description=raw.get("people_description", "none"),
        backend=f"ollama:{model_name}",
        frames_sent=len(frames),
    )


def _call_ollama(frames: list[Path], prompt: str, model: str, host: str) -> dict:
    images = []
    for f in frames:
        data = Path(f).read_bytes()
        images.append(base64.b64encode(data).decode("utf-8"))
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt, "images": images}],
        "format": "json",
        "stream": False,
    }
    response = httpx.post(f"{host}/api/chat", json=payload, timeout=120.0)
    response.raise_for_status()
    result = response.json()
    content = result.get("message", {}).get("content", "{}")
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"summary": content, "video_type": "unknown", "topics": [], "people_description": "none"}


def _list_ollama_models(host: str = DEFAULT_HOST) -> list[str]:
    try:
        r = httpx.get(f"{host}/api/tags", timeout=10)
        r.raise_for_status()
        data = r.json()
        return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return []
