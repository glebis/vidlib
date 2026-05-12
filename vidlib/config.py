import copy
import tomllib
from pathlib import Path

try:
    import tomli_w
except ImportError:
    tomli_w = None

DEFAULT_CONFIG = {
    "sync": {
        "enabled": False,
    },
    "transcribe": {
        "default_backend": "mlx",
        "groq": {
            "api_key_env": "GROQ_API_KEY",
            "model": "whisper-large-v3-turbo",
            "chunk_minutes": 20,
            "timeout": 120,
        },
        "mlx": {
            "model": "mlx-community/whisper-large-v3-turbo",
        },
    },
    "vision": {
        "default_backend": "ollama",
        "max_frames": 128,
        "min_frames": 8,
        "ollama": {
            "model": "qwen2.5vl:3b",
            "host": "http://localhost:11434",
        },
        "gemini": {
            "api_key_env": "GEMINI_API_KEY",
            "model": "gemini-2.5-flash",
        },
    },
}

def load_config(config_path: Path) -> dict:
    config_path = Path(config_path)
    if config_path.exists():
        with open(config_path, "rb") as f:
            user_cfg = tomllib.load(f)
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        _deep_merge(cfg, user_cfg)
        return cfg
    else:
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        save_config(config_path, cfg)
        return cfg

def save_config(config_path: Path, cfg: dict) -> None:
    if tomli_w is None:
        raise RuntimeError("tomli_w not installed — pip install tomli-w")
    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "wb") as f:
        tomli_w.dump(cfg, f)

def get_value(cfg: dict, dotted_key: str):
    keys = dotted_key.split(".")
    current = cfg
    for k in keys:
        if isinstance(current, dict) and k in current:
            current = current[k]
        else:
            return None
    return current

def set_value(cfg: dict, dotted_key: str, value) -> None:
    keys = dotted_key.split(".")
    current = cfg
    for k in keys[:-1]:
        if k not in current or not isinstance(current[k], dict):
            current[k] = {}
        current = current[k]
    current[keys[-1]] = value

def _deep_merge(base: dict, override: dict) -> None:
    for k, v in override.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            _deep_merge(base[k], v)
        else:
            base[k] = v
