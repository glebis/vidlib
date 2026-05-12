from unittest.mock import patch, MagicMock
from vidlib.sync import build_remote_path, build_rsync_command, sync_video

def test_build_remote_path():
    assert build_remote_path("2026-05-10", "reel", "20260510-reel-test.mp4") == "Videos/2026/reels/20260510-reel-test.mp4"

def test_build_remote_path_meeting():
    assert build_remote_path("2025-01-15", "meeting", "20250115-meeting-call.mp4") == "Videos/2025/meetings/20250115-meeting-call.mp4"

def test_build_remote_path_custom_base():
    assert build_remote_path("2026-05-10", "reel", "test.mp4", remote_base="/mnt/lacie/Media") == "/mnt/lacie/Media/2026/reels/test.mp4"

def test_build_rsync_command():
    cmd = build_rsync_command("/local/video.mp4", "Videos/2026/reels/video.mp4", "mac-mini")
    assert "rsync" in cmd[0]
    assert "mac-mini" in " ".join(cmd)
    assert "/local/video.mp4" in cmd

def test_build_rsync_command_dry_run():
    cmd = build_rsync_command("/local/video.mp4", "Videos/2026/reels/video.mp4", "mac-mini", dry_run=True)
    assert "--dry-run" in cmd

@patch("vidlib.sync.subprocess.run")
def test_sync_video_success(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
    result = sync_video("/local/video.mp4", "Videos/2026/reels/video.mp4", "mac-mini")
    assert result["success"] is True

@patch("vidlib.sync.subprocess.run")
def test_sync_video_failure(mock_run):
    mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="connection refused")
    result = sync_video("/local/video.mp4", "Videos/2026/reels/video.mp4", "mac-mini")
    assert result["success"] is False
    assert "connection refused" in result["error"]
