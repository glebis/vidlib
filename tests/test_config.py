from pathlib import Path
from vidlib.config import load_config, save_config, get_value, set_value, DEFAULT_CONFIG


def test_load_config_creates_default(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    assert cfg["transcribe"]["default_backend"] == "mlx"
    assert config_path.exists()

def test_load_config_reads_existing(tmp_path):
    config_path = tmp_path / "config.toml"
    config_path.write_text('[transcribe]\ndefault_backend = "groq"\n')
    cfg = load_config(config_path)
    assert cfg["transcribe"]["default_backend"] == "groq"

def test_save_config_roundtrip(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    cfg["transcribe"]["default_backend"] = "groq"
    save_config(config_path, cfg)
    cfg2 = load_config(config_path)
    assert cfg2["transcribe"]["default_backend"] == "groq"

def test_get_value_nested(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    assert get_value(cfg, "transcribe.default_backend") == "mlx"
    assert get_value(cfg, "transcribe.groq.model") == "whisper-large-v3-turbo"

def test_get_value_missing_returns_none(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    assert get_value(cfg, "transcribe.nonexistent") is None

def test_set_value_nested(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    set_value(cfg, "transcribe.mlx.model_path", "/custom/path")
    assert cfg["transcribe"]["mlx"]["model_path"] == "/custom/path"

def test_set_value_creates_intermediate(tmp_path):
    config_path = tmp_path / "config.toml"
    cfg = load_config(config_path)
    set_value(cfg, "transcribe.newbackend.model", "test-model")
    assert cfg["transcribe"]["newbackend"]["model"] == "test-model"

def test_default_config_structure():
    cfg = DEFAULT_CONFIG.copy()
    assert "transcribe" in cfg
    assert "groq" in cfg["transcribe"]
    assert "mlx" in cfg["transcribe"]
    assert cfg["transcribe"]["groq"]["api_key_env"] == "GROQ_API_KEY"
