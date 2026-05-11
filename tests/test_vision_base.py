import json
from pathlib import Path
from vidlib.vision.base import (
    FrameAnalysis, AppleVisionResult, VisionDescription, VisionResult, VISION_TYPES,
)

def test_frame_analysis():
    fa = FrameAnalysis(timestamp=1.5, path="/tmp/frame.jpg", ocr_text="Hello", face_count=2, person_count=2)
    assert fa.timestamp == 1.5
    assert fa.face_count == 2

def test_apple_vision_result():
    fa = FrameAnalysis(timestamp=0.0, path="/tmp/f.jpg", ocr_text="Test", face_count=1, person_count=1)
    avr = AppleVisionResult(frames_analyzed=1, has_text=True, has_faces=True, max_face_count=1, total_unique_text="Test", frame_analyses=[fa])
    assert avr.has_text is True
    assert avr.frames_analyzed == 1

def test_vision_description():
    vd = VisionDescription(summary="A person presenting slides", video_type="presentation", topics=["AI", "health"], people_description="one person speaking", backend="ollama:qwen2.5vl:3b", frames_sent=8)
    d = vd.to_dict()
    assert d["video_type"] == "presentation"
    assert d["topics"] == ["AI", "health"]

def test_vision_result():
    vr = VisionResult(apple_vision=None, description=VisionDescription(summary="Test", video_type="unknown", topics=[], people_description="none", backend="ollama:qwen2.5vl:3b", frames_sent=4), keyframe_count=16, duration_secs=30.0, raw={"test": True})
    assert vr.keyframe_count == 16
    assert vr.description.summary == "Test"

def test_vision_types_list():
    assert "screen-recording" in VISION_TYPES
    assert "talking-head" in VISION_TYPES
    assert "presentation" in VISION_TYPES
    assert "meeting" in VISION_TYPES
    assert "demo" in VISION_TYPES
    assert "unknown" in VISION_TYPES
    assert len(VISION_TYPES) == 11

def test_vision_description_to_dict():
    vd = VisionDescription(summary="Test", video_type="demo", topics=["tech"], people_description="none", backend="test", frames_sent=1)
    d = vd.to_dict()
    assert isinstance(d, dict)
    assert d["summary"] == "Test"
    j = json.dumps(d)
    assert "demo" in j
