import os
import time
from pathlib import Path
import httpx
from vidlib.transcribe.base import TranscribeRequest, TranscriptResult, Segment, ModelStatus

DEFAULT_MODEL = "whisper-large-v3-turbo"
API_URL = "https://api.groq.com/openai/v1/audio/transcriptions"

def default_model() -> str:
    return DEFAULT_MODEL

def check_runtime() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))

def check_model(model: str | None, model_path: str | None) -> ModelStatus:
    return ModelStatus(installed=True, path=None, size_bytes=None, name=model or DEFAULT_MODEL)

def transcribe(request: TranscribeRequest) -> TranscriptResult:
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set")
    model = request.model or DEFAULT_MODEL
    audio_files = _get_audio_files(request.audio_path)
    all_segments = []
    all_text = []
    time_offset = 0.0
    last_raw = {}
    for audio_file in audio_files:
        raw = _call_groq_api(audio_file, model, request.language, api_key)
        last_raw = raw
        text = raw.get("text", "").strip()
        all_text.append(text)
        chunk_end = 0.0
        for seg in raw.get("segments", []):
            start = round(seg.get("start", 0.0) + time_offset, 2)
            end = round(seg.get("end", 0.0) + time_offset, 2)
            all_segments.append(Segment(start=start, end=end, text=seg.get("text", "").strip()))
            chunk_end = seg.get("end", 0.0)
        # Groq segment ends are used as an approximate chunk duration for contiguous ffmpeg chunks.
        time_offset += chunk_end
    return TranscriptResult(
        text=" ".join(all_text),
        segments=all_segments,
        language=last_raw.get("language"),
        backend="groq",
        model=model,
        duration_secs=all_segments[-1].end if all_segments else 0.0,
    )

def _get_audio_files(audio_path: Path) -> list[Path]:
    audio_path = Path(audio_path)
    if audio_path.is_file():
        return [audio_path]
    return sorted(audio_path.parent.glob(f"{audio_path.stem}_chunk_*.mp3"))

def _call_groq_api(audio_path: Path, model: str, language: str | None, api_key: str, retries: int = 3) -> dict:
    headers = {"Authorization": f"Bearer {api_key}"}
    data = {"model": model, "response_format": "verbose_json"}
    if language:
        data["language"] = language
    for attempt in range(retries):
        try:
            with open(audio_path, "rb") as f:
                files = {"file": (audio_path.name, f, "audio/mpeg")}
                response = httpx.post(API_URL, headers=headers, data=data, files=files, timeout=120.0)
            if response.status_code == 429:
                time.sleep(min(2 ** attempt * 5, 60))
                continue
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if attempt == retries - 1:
                raise RuntimeError(f"Groq API error: {e.response.status_code} {e.response.text}") from e
            time.sleep(2 ** attempt)
        except httpx.TimeoutException:
            if attempt == retries - 1:
                raise RuntimeError("Groq API timeout after retries")
            time.sleep(2 ** attempt)
    raise RuntimeError("Groq API failed after retries")
