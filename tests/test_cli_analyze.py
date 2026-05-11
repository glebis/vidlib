import json
import shutil
from pathlib import Path
from unittest.mock import patch
from click.testing import CliRunner
from vidlib.cli import cli
from vidlib.vision.base import VisionDescription, AppleVisionResult, FrameAnalysis
from vidlib.transcribe.base import ModelStatus

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def _mock_apple_result():
    return AppleVisionResult(
        frames_analyzed=4, has_text=True, has_faces=True, max_face_count=1,
        total_unique_text="Hello World",
        frame_analyses=[
            FrameAnalysis(0.0, "/tmp/f1.jpg", "Hello World", 1, 1),
            FrameAnalysis(1.0, "/tmp/f2.jpg", "", 0, 0),
            FrameAnalysis(1.5, "/tmp/f3.jpg", "", 1, 1),
            FrameAnalysis(2.0, "/tmp/f4.jpg", "", 0, 0),
        ],
    )

def _mock_description():
    return VisionDescription(
        summary="A short test video with text overlay",
        video_type="demo",
        topics=["testing"],
        people_description="one person visible",
        backend="ollama:qwen2.5vl:3b",
        frames_sent=4,
    )

@patch("vidlib.vision.ollama_vlm.describe")
@patch("vidlib.vision.ollama_vlm.check_runtime", return_value=True)
@patch("vidlib.vision.ollama_vlm.check_model")
@patch("vidlib.vision.apple_vision.analyze_frames")
@patch("vidlib.vision.keyframes.extract_keyframes")
def test_analyze_by_id(mock_kf, mock_av, mock_check, mock_runtime, mock_describe, tmp_path):
    mock_check.return_value = ModelStatus(installed=True, path=None, size_bytes=None, name="qwen2.5vl:3b")
    mock_kf.return_value = [tmp_path / "f1.jpg", tmp_path / "f2.jpg"]
    for f in mock_kf.return_value:
        f.write_bytes(b"fake jpg")
    mock_av.return_value = _mock_apple_result()
    mock_describe.return_value = _mock_description()
    video = tmp_path / "test.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    runner.invoke(cli, ["add", str(video), "--type", "demo", "--slug", "test", "--date", "2026-05-10", "--no-llm"])
    result = runner.invoke(cli, ["analyze", "1", "--backend", "ollama"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["vision_type"] == "demo"
    assert data["data"]["vision_summary"] == "A short test video with text overlay"

@patch("vidlib.vision.ollama_vlm.describe")
@patch("vidlib.vision.ollama_vlm.check_runtime", return_value=True)
@patch("vidlib.vision.ollama_vlm.check_model")
@patch("vidlib.vision.apple_vision.analyze_frames")
@patch("vidlib.vision.keyframes.extract_keyframes")
def test_analyze_by_path(mock_kf, mock_av, mock_check, mock_runtime, mock_describe, tmp_path):
    mock_check.return_value = ModelStatus(installed=True, path=None, size_bytes=None, name="qwen2.5vl:3b")
    mock_kf.return_value = [tmp_path / "f1.jpg"]
    (tmp_path / "f1.jpg").write_bytes(b"fake")
    mock_av.return_value = _mock_apple_result()
    mock_describe.return_value = _mock_description()
    result = CliRunner().invoke(cli, ["analyze", str(FIXTURE), "--backend", "ollama"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["vision_type"] == "demo"

def test_analyze_unknown_backend():
    result = CliRunner().invoke(cli, ["analyze", str(FIXTURE), "--backend", "nonexistent"])
    data = json.loads(result.output)
    assert data["status"] == "error"
