from pathlib import Path
from vidlib.hasher import hash_file

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"

def test_hash_returns_hex_string():
    result = hash_file(FIXTURE)
    assert isinstance(result, str)
    assert len(result) == 64

def test_hash_is_deterministic():
    assert hash_file(FIXTURE) == hash_file(FIXTURE)

def test_hash_nonexistent_returns_none():
    assert hash_file(Path("/tmp/nonexistent_abc123.mp4")) is None

def test_hash_small_file(tmp_path):
    f = tmp_path / "tiny.bin"
    f.write_bytes(b"hello")
    result = hash_file(f)
    assert isinstance(result, str)
    assert len(result) == 64
