import math
from pathlib import Path
from unittest.mock import patch, MagicMock
from vidlib.vision.keyframes import extract_keyframes, compute_target_frames, _is_black_frame, _scene_change_extract

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def test_compute_target_frames_short():
    assert compute_target_frames(10) == 16

def test_compute_target_frames_medium():
    result = compute_target_frames(60)
    assert 20 <= result <= 30

def test_compute_target_frames_long():
    result = compute_target_frames(5400)
    assert result == 128

def test_compute_target_frames_min():
    assert compute_target_frames(1) == 8

def test_extract_keyframes_returns_files(tmp_path):
    frames = extract_keyframes(FIXTURE, tmp_path)
    assert len(frames) >= 1
    for f in frames:
        assert f.exists()
        assert f.suffix == ".jpg"

def test_extract_keyframes_named_with_timestamp(tmp_path):
    frames = extract_keyframes(FIXTURE, tmp_path)
    assert len(frames) >= 1
    for f in frames:
        assert "frame_" in f.name

def test_extract_keyframes_respects_max(tmp_path):
    frames = extract_keyframes(FIXTURE, tmp_path, max_frames=4)
    assert len(frames) <= 4

def test_extract_keyframes_nonexistent():
    frames = extract_keyframes(Path("/tmp/nonexistent_abc.mp4"), Path("/tmp"))
    assert frames == []

def test_is_black_frame(tmp_path):
    from PIL import Image
    black = tmp_path / "black.jpg"
    Image.new("RGB", (100, 100), (0, 0, 0)).save(black)
    assert _is_black_frame(black) is True
    white = tmp_path / "white.jpg"
    Image.new("RGB", (100, 100), (255, 255, 255)).save(white)
    assert _is_black_frame(white) is False

@patch("vidlib.vision.keyframes.subprocess.run")
def test_scene_change_extract_caps_frames(mock_run, tmp_path):
    mock_run.return_value = MagicMock(stderr="")
    _scene_change_extract(FIXTURE, tmp_path, target=5)
    cmd = mock_run.call_args.args[0]
    assert "-frames:v" in cmd
    assert cmd[cmd.index("-frames:v") + 1] == "15"
