from vidlib.transcribe.base import TranscribeRequest, TranscriptResult, Segment, ModelStatus

BACKENDS = {}

def register_backend(name: str, module):
    BACKENDS[name] = module

def get_backend(name: str):
    if name not in BACKENDS:
        _load_backends()
    if name not in BACKENDS:
        raise ValueError(f"Unknown backend: {name}. Available: {list(BACKENDS.keys())}")
    return BACKENDS[name]

def list_backends() -> dict:
    _load_backends()
    return dict(BACKENDS)

def auto_detect_backend() -> str | None:
    _load_backends()
    for name, backend in BACKENDS.items():
        if backend.check_runtime():
            status = backend.check_model(None, None)
            if status.installed:
                return name
    return None

def _load_backends():
    if BACKENDS:
        return
    try:
        from vidlib.transcribe import mlx as mlx_backend
        BACKENDS["mlx"] = mlx_backend
    except ImportError:
        pass
    try:
        from vidlib.transcribe import groq as groq_backend
        BACKENDS["groq"] = groq_backend
    except ImportError:
        pass
