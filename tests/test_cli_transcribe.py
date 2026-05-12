import json
import shutil
from pathlib import Path
from unittest.mock import patch
from click.testing import CliRunner
from vidlib.cli import cli
from vidlib.transcribe.base import TranscriptResult, Segment, ModelStatus

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def _mock_transcript():
    return TranscriptResult(
        text="This is a test transcript",
        segments=[Segment(0.0, 1.0, "This is"), Segment(1.0, 2.0, "a test transcript")],
        language="en", backend="mlx", model="whisper-large-v3-turbo", duration_secs=2.0,
    )

@patch("vidlib.transcribe.mlx.transcribe")
@patch("vidlib.transcribe.mlx.check_runtime", return_value=True)
@patch("vidlib.transcribe.mlx.check_model")
@patch("vidlib.transcribe.audio.extract_audio")
def test_transcribe_by_id(mock_extract, mock_check_model, mock_runtime, mock_transcribe, tmp_path):
    mock_check_model.return_value = ModelStatus(installed=True, path="/fake", size_bytes=100, name="test")
    mock_extract.return_value = tmp_path / "audio.wav"
    (tmp_path / "audio.wav").write_bytes(b"fake audio")
    mock_transcribe.return_value = _mock_transcript()
    video = tmp_path / "test.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    runner.invoke(cli, ["add", str(video), "--type", "demo", "--slug", "test", "--date", "2026-05-10", "--no-llm"])
    result = runner.invoke(cli, ["transcribe", "1", "--backend", "mlx"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["transcript"] == "This is a test transcript"
    assert data["data"]["transcript_backend"] == "mlx:whisper-large-v3-turbo"

@patch("vidlib.transcribe.mlx.transcribe")
@patch("vidlib.transcribe.mlx.check_runtime", return_value=True)
@patch("vidlib.transcribe.mlx.check_model")
@patch("vidlib.transcribe.audio.extract_audio")
def test_transcribe_by_path(mock_extract, mock_check_model, mock_runtime, mock_transcribe, tmp_path):
    mock_check_model.return_value = ModelStatus(installed=True, path="/fake", size_bytes=100, name="test")
    mock_extract.return_value = tmp_path / "audio.wav"
    (tmp_path / "audio.wav").write_bytes(b"fake audio")
    mock_transcribe.return_value = _mock_transcript()
    result = CliRunner().invoke(cli, ["transcribe", str(FIXTURE), "--backend", "mlx"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["text"] == "This is a test transcript"

def test_transcribe_backend_not_available(tmp_path):
    video = tmp_path / "test.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    runner.invoke(cli, ["add", str(video), "--type", "demo", "--slug", "test", "--date", "2026-05-10", "--no-llm"])
    result = runner.invoke(cli, ["transcribe", "1", "--backend", "nonexistent"])
    data = json.loads(result.output)
    assert data["status"] == "error"

@patch("vidlib.transcribe.groq.transcribe")
@patch("vidlib.transcribe.groq.check_runtime", return_value=True)
@patch("vidlib.transcribe.groq.check_model")
@patch("vidlib.transcribe.audio.extract_audio_chunked")
def test_transcribe_groq_uses_chunked_audio(mock_extract_chunked, mock_check_model, mock_runtime, mock_transcribe, tmp_path):
    mock_check_model.return_value = ModelStatus(installed=True, path=None, size_bytes=None, name="test")
    chunk = tmp_path / "sample_chunk_000.mp3"
    chunk.write_bytes(b"fake audio")
    mock_extract_chunked.return_value = [chunk]
    mock_transcribe.return_value = _mock_transcript()
    result = CliRunner().invoke(cli, ["transcribe", str(FIXTURE), "--backend", "groq"])
    assert result.exit_code == 0, result.output
    assert mock_extract_chunked.called
