from pathlib import Path
from vidlib.probe import probe_file

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def test_probe_returns_metadata():
    result = probe_file(FIXTURE)
    assert result["duration_secs"] > 0
    assert result["width"] == 320
    assert result["height"] == 240
    assert result["codec"] is not None
    assert result["filesize"] > 0

def test_probe_nonexistent_file():
    result = probe_file(Path("/tmp/nonexistent_video_abc123.mp4"))
    assert result is None

def test_probe_returns_expected_keys():
    result = probe_file(FIXTURE)
    expected_keys = {"duration_secs", "width", "height", "codec", "filesize", "creation_time"}
    assert expected_keys.issubset(result.keys())
