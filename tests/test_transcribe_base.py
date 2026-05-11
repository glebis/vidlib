from vidlib.transcribe.base import TranscribeRequest, TranscriptResult, Segment, ModelStatus
from pathlib import Path
import json

def test_segment_creation():
    s = Segment(start=0.0, end=1.5, text="Hello")
    assert s.start == 0.0
    assert s.end == 1.5
    assert s.text == "Hello"

def test_transcript_result_to_dict():
    result = TranscriptResult(
        text="Hello world",
        segments=[Segment(0.0, 1.0, "Hello"), Segment(1.0, 2.0, "world")],
        language="en", backend="mlx", model="whisper-large-v3-turbo", duration_secs=2.0,
    )
    d = result.to_dict()
    assert d["text"] == "Hello world"
    assert len(d["segments"]) == 2
    assert d["segments"][0]["start"] == 0.0
    assert d["backend"] == "mlx"

def test_transcript_result_segments_json():
    result = TranscriptResult(
        text="Test", segments=[Segment(0.0, 1.0, "Test")],
        language=None, backend="groq", model="whisper-large-v3-turbo", duration_secs=1.0,
    )
    j = result.segments_json()
    parsed = json.loads(j)
    assert len(parsed) == 1
    assert parsed[0]["text"] == "Test"

def test_model_status():
    ms = ModelStatus(installed=True, path="/some/path", size_bytes=3_000_000_000, name="whisper-large-v3-turbo")
    assert ms.installed is True
    assert ms.size_bytes == 3_000_000_000

def test_transcribe_request_defaults():
    req = TranscribeRequest(audio_path=Path("/tmp/audio.wav"))
    assert req.language is None
    assert req.model is None
    assert req.model_path is None
