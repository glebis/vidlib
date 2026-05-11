import json
from pathlib import Path
from unittest.mock import patch, MagicMock
from vidlib.vision.ollama_vlm import check_runtime, check_model, default_model, describe

def test_default_model():
    assert "qwen" in default_model().lower() or "vl" in default_model().lower()

@patch("vidlib.vision.ollama_vlm.httpx.get")
def test_check_runtime_ollama_running(mock_get):
    mock_get.return_value = MagicMock(status_code=200)
    assert check_runtime() is True

@patch("vidlib.vision.ollama_vlm.httpx.get")
def test_check_runtime_ollama_down(mock_get):
    mock_get.side_effect = Exception("connection refused")
    assert check_runtime() is False

@patch("vidlib.vision.ollama_vlm._list_ollama_models")
def test_check_model_installed(mock_list):
    mock_list.return_value = ["qwen2.5vl:3b", "llama3:8b"]
    status = check_model("qwen2.5vl:3b")
    assert status.installed is True

@patch("vidlib.vision.ollama_vlm._list_ollama_models")
def test_check_model_not_installed(mock_list):
    mock_list.return_value = ["llama3:8b"]
    status = check_model("qwen2.5vl:3b")
    assert status.installed is False

@patch("vidlib.vision.ollama_vlm._call_ollama")
def test_describe_returns_valid_description(mock_call):
    mock_call.return_value = {"summary": "A person presenting slides about health data", "video_type": "presentation", "topics": ["health", "data"], "people_description": "one person speaking"}
    frames = [Path("/tmp/frame.jpg")]
    result = describe(frames, "context text")
    assert result.video_type == "presentation"
    assert "health" in result.topics
    assert result.backend.startswith("ollama:")

@patch("vidlib.vision.ollama_vlm._call_ollama")
def test_describe_handles_invalid_type(mock_call):
    mock_call.return_value = {"summary": "Some video", "video_type": "not-a-real-type", "topics": [], "people_description": "none"}
    frames = [Path("/tmp/frame.jpg")]
    result = describe(frames, "")
    assert result.video_type == "unknown"
