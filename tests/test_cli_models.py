import json
from pathlib import Path
from click.testing import CliRunner
from vidlib.cli import cli

def test_models_list(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["models", "list"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert isinstance(data["data"], list)

def test_models_scan(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["models", "scan"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"

def test_models_path_registers(tmp_path):
    model_dir = tmp_path / "my-model"
    model_dir.mkdir()
    (model_dir / "config.json").write_text("{}")
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["models", "path", "mlx", str(model_dir)])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["path"] == str(model_dir)

def test_models_path_rejects_missing():
    runner = CliRunner()
    result = runner.invoke(cli, ["models", "path", "mlx", "/nonexistent/path/abc"])
    data = json.loads(result.output)
    assert data["status"] == "error"

def test_models_install_json_mode(tmp_path):
    runner = CliRunner(env={"VIDLIB_CONFIG": str(tmp_path / "config.toml")})
    result = runner.invoke(cli, ["models", "install", "mlx"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "action_required"
    assert "install_command" in data["data"]
