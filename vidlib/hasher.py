import hashlib
from pathlib import Path

CHUNK_SIZE = 65536

def hash_file(path: Path) -> str | None:
    path = Path(path)
    if not path.exists():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        data = f.read(CHUNK_SIZE)
        if data:
            h.update(data)
    return h.hexdigest()
