from pathlib import Path
from unittest.mock import patch, MagicMock
from vidlib.transcribe.mlx import check_runtime, check_model, default_model, transcribe
from vidlib.transcribe.base import TranscribeRequest

def test_default_model():
    assert "whisper" in default_model().lower()

def test_check_runtime():
    result = check_runtime()
    assert isinstance(result, bool)

@patch("vidlib.transcribe.mlx._find_model_path")
def test_check_model_found(mock_find):
    mock_find.return_value = "/fake/path/whisper"
    status = check_model(None, None)
    assert status.installed is True
    assert status.path == "/fake/path/whisper"

@patch("vidlib.transcribe.mlx._find_model_path")
def test_check_model_not_found(mock_find):
    mock_find.return_value = None
    status = check_model(None, None)
    assert status.installed is False

def test_check_model_with_custom_path(tmp_path):
    model_dir = tmp_path / "my-model"
    model_dir.mkdir()
    (model_dir / "config.json").write_text("{}")
    status = check_model(None, str(model_dir))
    assert status.installed is True
    assert status.path == str(model_dir)

def test_check_model_custom_path_missing():
    status = check_model(None, "/nonexistent/path/abc123")
    assert status.installed is False

@patch("vidlib.transcribe.mlx.mlx_whisper")
@patch("vidlib.transcribe.mlx._find_model_path")
def test_transcribe_returns_result(mock_find, mock_mlx):
    mock_find.return_value = "/fake/model"
    mock_mlx.transcribe.return_value = {
        "text": "Hello world",
        "segments": [{"start": 0.0, "end": 1.5, "text": "Hello world"}],
        "language": "en",
    }
    req = TranscribeRequest(audio_path=Path("/tmp/test.wav"))
    result = transcribe(req)
    assert result.text == "Hello world"
    assert len(result.segments) == 1
    assert result.backend == "mlx"
    assert result.language == "en"
