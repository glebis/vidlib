from vidlib.vision.select import select_representative_frames
from vidlib.vision.base import FrameAnalysis

def _make_analyses(count, text_at=None, faces_at=None):
    text_at = text_at or []
    faces_at = faces_at or []
    return [
        FrameAnalysis(timestamp=float(i), path=f"/tmp/frame_{i:04d}_{float(i):.1f}s.jpg",
            ocr_text=f"Text on slide {i}" if i in text_at else "",
            face_count=2 if i in faces_at else 0, person_count=2 if i in faces_at else 0)
        for i in range(count)
    ]

def test_select_returns_max_count():
    analyses = _make_analyses(20)
    selected = select_representative_frames(analyses, max_frames=8)
    assert len(selected) <= 8

def test_select_includes_first_and_last():
    analyses = _make_analyses(20)
    selected = select_representative_frames(analyses, max_frames=8)
    timestamps = [a.timestamp for a in selected]
    assert 0.0 in timestamps
    assert 19.0 in timestamps

def test_select_prefers_text_frames():
    analyses = _make_analyses(20, text_at=[5, 10])
    selected = select_representative_frames(analyses, max_frames=8)
    timestamps = [a.timestamp for a in selected]
    assert 5.0 in timestamps or 10.0 in timestamps

def test_select_prefers_face_frames():
    analyses = _make_analyses(20, faces_at=[7])
    selected = select_representative_frames(analyses, max_frames=8)
    timestamps = [a.timestamp for a in selected]
    assert 7.0 in timestamps

def test_select_few_frames_returns_all():
    analyses = _make_analyses(3)
    selected = select_representative_frames(analyses, max_frames=8)
    assert len(selected) == 3

def test_select_temporal_diversity():
    analyses = _make_analyses(100)
    selected = select_representative_frames(analyses, max_frames=8)
    timestamps = sorted([a.timestamp for a in selected])
    window = 100 * 0.1
    for i in range(len(timestamps) - 1):
        if i == 0:
            continue
        assert timestamps[i+1] - timestamps[i] >= window * 0.5
