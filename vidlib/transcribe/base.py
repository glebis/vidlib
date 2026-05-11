from dataclasses import dataclass, asdict
from pathlib import Path
import json

@dataclass
class Segment:
    start: float
    end: float
    text: str

@dataclass
class TranscribeRequest:
    audio_path: Path
    language: str | None = None
    model: str | None = None
    model_path: str | None = None

@dataclass
class TranscriptResult:
    text: str
    segments: list[Segment]
    language: str | None
    backend: str
    model: str
    duration_secs: float

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "segments": [asdict(s) for s in self.segments],
            "language": self.language,
            "backend": self.backend,
            "model": self.model,
            "duration_secs": self.duration_secs,
        }

    def segments_json(self) -> str:
        return json.dumps([asdict(s) for s in self.segments])

@dataclass
class ModelStatus:
    installed: bool
    path: str | None
    size_bytes: int | None
    name: str
