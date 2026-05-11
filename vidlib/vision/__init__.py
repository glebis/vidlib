from vidlib.vision.base import (
    FrameAnalysis, AppleVisionResult, VisionDescription, VisionResult, VISION_TYPES,
)
from vidlib.transcribe.base import ModelStatus

BACKENDS = {}

def get_backend(name: str):
    if name not in BACKENDS:
        _load_backends()
    if name not in BACKENDS:
        raise ValueError(f"Unknown vision backend: {name}. Available: {list(BACKENDS.keys())}")
    return BACKENDS[name]

def list_backends() -> dict:
    _load_backends()
    return dict(BACKENDS)

def auto_detect_backend() -> str | None:
    _load_backends()
    for name, backend in BACKENDS.items():
        if backend.check_runtime():
            status = backend.check_model(None)
            if status.installed:
                return name
    return None

def _load_backends():
    if BACKENDS:
        return
    try:
        from vidlib.vision import ollama_vlm
        BACKENDS["ollama"] = ollama_vlm
    except ImportError:
        pass
    try:
        from vidlib.vision import gemini_vlm
        BACKENDS["gemini"] = gemini_vlm
    except ImportError:
        pass
