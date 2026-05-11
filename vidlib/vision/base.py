from dataclasses import dataclass, asdict
from pathlib import Path

VISION_TYPES = (
    "screen-recording", "talking-head", "presentation", "meeting",
    "demo", "interview", "b-roll", "livestream", "animation",
    "document", "unknown",
)

@dataclass
class FrameAnalysis:
    timestamp: float
    path: str
    ocr_text: str
    face_count: int
    person_count: int

@dataclass
class AppleVisionResult:
    frames_analyzed: int
    has_text: bool
    has_faces: bool
    max_face_count: int
    total_unique_text: str
    frame_analyses: list[FrameAnalysis]

@dataclass
class VisionDescription:
    summary: str
    video_type: str
    topics: list[str]
    people_description: str
    backend: str
    frames_sent: int

    def to_dict(self) -> dict:
        return asdict(self)

@dataclass
class VisionResult:
    apple_vision: AppleVisionResult | None
    description: VisionDescription | None
    keyframe_count: int
    duration_secs: float
    raw: dict
