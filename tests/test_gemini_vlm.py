import os
from pathlib import Path
from unittest.mock import patch, MagicMock
from vidlib.vision.gemini_vlm import check_runtime, check_model, default_model, describe

def test_default_model():
    assert "gemini" in default_model().lower()

def test_check_runtime_with_key():
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test"}):
        assert check_runtime() is True

def test_check_runtime_without_key():
    env = os.environ.copy()
    env.pop("GEMINI_API_KEY", None)
    env.pop("GOOGLE_API_KEY", None)
    with patch.dict(os.environ, env, clear=True):
        assert check_runtime() is False

def test_check_model_always_installed():
    status = check_model(None)
    assert status.installed is True

@patch("vidlib.vision.gemini_vlm._call_gemini")
def test_describe_returns_description(mock_call):
    mock_call.return_value = {"summary": "Screen recording of code editor", "video_type": "screen-recording", "topics": ["coding", "python"], "people_description": "none"}
    result = describe([Path("/tmp/frame.jpg")], "context")
    assert result.video_type == "screen-recording"
    assert result.backend.startswith("gemini:")
