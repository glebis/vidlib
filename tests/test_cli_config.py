import json
from click.testing import CliRunner
from vidlib.cli import cli

def test_config_show(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["config", "--show"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert "transcribe" in data["data"]

def test_config_set(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["config", "--set", "transcribe.default_backend=groq"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    result = runner.invoke(cli, ["config", "--show"])
    data = json.loads(result.output)
    assert data["data"]["transcribe"]["default_backend"] == "groq"

def test_config_set_nested(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["config", "--set", "transcribe.mlx.model_path=/custom/path"])
    assert result.exit_code == 0
    result = runner.invoke(cli, ["config", "--show"])
    data = json.loads(result.output)
    assert data["data"]["transcribe"]["mlx"]["model_path"] == "/custom/path"

def test_config_set_coerces_types(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    assert runner.invoke(cli, ["config", "--set", "sync.enabled=false"]).exit_code == 0
    assert runner.invoke(cli, ["config", "--set", "vision.max_frames=12"]).exit_code == 0
    assert runner.invoke(cli, ["config", "--set", "transcribe.groq.timeout=2.5"]).exit_code == 0
    result = runner.invoke(cli, ["config", "--show"])
    data = json.loads(result.output)
    assert data["data"]["sync"]["enabled"] is False
    assert data["data"]["vision"]["max_frames"] == 12
    assert data["data"]["transcribe"]["groq"]["timeout"] == 2.5
