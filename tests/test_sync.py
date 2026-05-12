import json
from unittest.mock import patch, MagicMock
from click.testing import CliRunner
from vidlib.cli import cli
from vidlib.sync import build_remote_path, build_rsync_command, sync_video

def test_build_remote_path():
    assert build_remote_path("2026-05-10", "reel", "20260510-reel-test.mp4") == "Videos/2026/reels/20260510-reel-test.mp4"

def test_build_remote_path_meeting():
    assert build_remote_path("2025-01-15", "meeting", "20250115-meeting-call.mp4") == "Videos/2025/meetings/20250115-meeting-call.mp4"

def test_build_remote_path_custom_base():
    assert build_remote_path("2026-05-10", "reel", "test.mp4", remote_base="/mnt/lacie/Media") == "/mnt/lacie/Media/2026/reels/test.mp4"

def test_build_rsync_command():
    cmd = build_rsync_command("/local/video.mp4", "Videos/2026/reels/video.mp4", "example-host")
    assert "rsync" in cmd[0]
    assert "example-host" in " ".join(cmd)
    assert "/local/video.mp4" in cmd

def test_build_rsync_command_dry_run():
    cmd = build_rsync_command("/local/video.mp4", "Videos/2026/reels/video.mp4", "example-host", dry_run=True)
    assert "--dry-run" in cmd

@patch("vidlib.sync.subprocess.run")
def test_sync_video_success(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
    result = sync_video("/local/video.mp4", "Videos/2026/reels/video.mp4", "example-host")
    assert result["success"] is True

@patch("vidlib.sync.subprocess.run")
def test_sync_video_failure(mock_run):
    mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="connection refused")
    result = sync_video("/local/video.mp4", "Videos/2026/reels/video.mp4", "example-host")
    assert result["success"] is False
    assert "connection refused" in result["error"]

@patch("vidlib.sync.subprocess.run")
def test_sync_video_quotes_remote_dir(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
    sync_video("/local/video.mp4", "Videos/2026/reels/unsafe;name.mp4", "example-host")
    assert mock_run.call_args_list[0].args[0][2] == "mkdir -p Videos/2026/reels"

@patch("vidlib.sync.subprocess.run")
def test_sync_video_quotes_remote_dir_with_metacharacters(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
    sync_video("/local/video.mp4", "Videos/2026/reels;rm -rf x/video.mp4", "example-host")
    assert mock_run.call_args_list[0].args[0][2] == "mkdir -p 'Videos/2026/reels;rm -rf x'"

def test_sync_missing_id_errors(tmp_path):
    config_path = tmp_path / "config.toml"
    config_path.write_text('[sync]\nenabled = true\nssh_host = "example-host"\nremote_base = "Videos"\n')
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db"), "VIDLIB_CONFIG": str(config_path)})
    result = runner.invoke(cli, ["sync", "--id", "999"])
    assert result.exit_code == 1
    data = json.loads(result.output)
    assert data["status"] == "error"
    assert "Video not found" in data["error"]
