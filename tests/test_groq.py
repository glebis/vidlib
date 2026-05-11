import os
from pathlib import Path
from unittest.mock import patch, MagicMock
from vidlib.transcribe.groq import check_runtime, check_model, default_model, transcribe
from vidlib.transcribe.base import TranscribeRequest

def test_default_model():
    assert default_model() == "whisper-large-v3-turbo"

def test_check_runtime_with_key():
    with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
        assert check_runtime() is True

def test_check_runtime_without_key():
    env = os.environ.copy()
    env.pop("GROQ_API_KEY", None)
    with patch.dict(os.environ, env, clear=True):
        assert check_runtime() is False

def test_check_model_always_installed():
    status = check_model(None, None)
    assert status.installed is True
    assert status.path is None

@patch("vidlib.transcribe.groq._call_groq_api")
def test_transcribe_single_chunk(mock_api):
    mock_api.return_value = {
        "text": "Hello from Groq",
        "segments": [{"start": 0.0, "end": 2.0, "text": "Hello from Groq"}],
        "language": "en",
    }
    req = TranscribeRequest(audio_path=Path("/tmp/test.mp3"))
    with patch("vidlib.transcribe.groq._get_audio_files") as mock_files:
        mock_files.return_value = [Path("/tmp/test.mp3")]
        result = transcribe(req)
    assert result.text == "Hello from Groq"
    assert result.backend == "groq"
    assert len(result.segments) == 1

@patch("vidlib.transcribe.groq._call_groq_api")
def test_transcribe_multiple_chunks(mock_api):
    mock_api.side_effect = [
        {"text": "First chunk", "segments": [{"start": 0.0, "end": 10.0, "text": "First chunk"}], "language": "en"},
        {"text": "Second chunk", "segments": [{"start": 0.0, "end": 5.0, "text": "Second chunk"}], "language": "en"},
    ]
    req = TranscribeRequest(audio_path=Path("/tmp/test.mp3"))
    with patch("vidlib.transcribe.groq._get_audio_files") as mock_files:
        mock_files.return_value = [Path("/tmp/chunk_000.mp3"), Path("/tmp/chunk_001.mp3")]
        result = transcribe(req)
    assert "First chunk" in result.text
    assert "Second chunk" in result.text
    assert len(result.segments) == 2
    assert result.segments[1].start == 10.0
