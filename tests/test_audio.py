from pathlib import Path
from vidlib.transcribe.audio import extract_audio, extract_audio_chunked

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def test_extract_audio_wav(tmp_path):
    result = extract_audio(FIXTURE, tmp_path, format="wav")
    assert result.exists()
    assert result.suffix == ".wav"
    assert result.stat().st_size > 0

def test_extract_audio_mp3(tmp_path):
    result = extract_audio(FIXTURE, tmp_path, format="mp3")
    assert result.exists()
    assert result.suffix == ".mp3"

def test_extract_audio_nonexistent():
    result = extract_audio(Path("/tmp/nonexistent_abc.mp4"), Path("/tmp"), format="wav")
    assert result is None

def test_extract_audio_chunked(tmp_path):
    chunks = extract_audio_chunked(FIXTURE, tmp_path, chunk_minutes=1, format="mp3")
    assert len(chunks) >= 1
    for c in chunks:
        assert c.exists()
        assert c.suffix == ".mp3"
