from pathlib import Path
import importlib.util
from vidlib.transcribe.base import TranscribeRequest, TranscriptResult, Segment, ModelStatus

DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
mlx_whisper = None

def default_model() -> str:
    return DEFAULT_MODEL

def check_runtime() -> bool:
    return mlx_whisper is not None or importlib.util.find_spec("mlx_whisper") is not None

def check_model(model: str | None, model_path: str | None) -> ModelStatus:
    name = model or DEFAULT_MODEL
    if model_path:
        p = Path(model_path)
        if p.exists() and p.is_dir():
            return ModelStatus(installed=True, path=str(p), size_bytes=_dir_size(p), name=name)
        return ModelStatus(installed=False, path=None, size_bytes=None, name=name)
    found = _find_model_path(name)
    if found:
        p = Path(found)
        return ModelStatus(installed=True, path=found, size_bytes=_dir_size(p), name=name)
    return ModelStatus(installed=False, path=None, size_bytes=None, name=name)

def transcribe(request: TranscribeRequest) -> TranscriptResult:
    global mlx_whisper
    if mlx_whisper is None:
        try:
            import mlx_whisper as mlx_whisper_mod
        except ImportError as e:
            raise RuntimeError("mlx_whisper not installed. pip install mlx-whisper") from e
        mlx_whisper = mlx_whisper_mod
    model_name = request.model or DEFAULT_MODEL
    model_path = request.model_path or _find_model_path(model_name)
    kwargs = {"path_or_hf_repo": model_path or model_name}
    if request.language:
        kwargs["language"] = request.language
    raw = mlx_whisper.transcribe(str(request.audio_path), **kwargs)
    segments = []
    for seg in raw.get("segments", []):
        segments.append(Segment(
            start=round(seg.get("start", 0.0), 2),
            end=round(seg.get("end", 0.0), 2),
            text=seg.get("text", "").strip(),
        ))
    return TranscriptResult(
        text=raw.get("text", "").strip(),
        segments=segments,
        language=raw.get("language"),
        backend="mlx",
        model=model_name,
        duration_secs=segments[-1].end if segments else 0.0,
    )

def _find_model_path(model_name: str) -> str | None:
    hf_name = model_name.replace("/", "--")
    search_paths = [
        Path.home() / ".cache" / "huggingface" / "hub" / f"models--{hf_name}",
        Path.home() / "Library" / "Caches" / "huggingface" / "hub" / f"models--{hf_name}",
    ]
    for p in search_paths:
        if p.exists() and p.is_dir():
            snapshots = p / "snapshots"
            if snapshots.exists():
                latest = sorted(snapshots.iterdir())
                if latest:
                    return str(latest[-1])
            return str(p)
    return None

def _dir_size(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
