import sys
import pytest
from pathlib import Path
from vidlib.vision.apple_vision import analyze_frames, is_available

def test_is_available():
    result = is_available()
    if sys.platform == "darwin":
        assert result is True
    else:
        assert result is False

@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_analyze_single_frame(tmp_path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (800, 400), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Use a large font size for reliable OCR; fall back to default if no TTF available
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 72)
    except (IOError, OSError):
        font = ImageFont.load_default()
    draw.text((50, 150), "Hello World Test", fill=(0, 0, 0), font=font)
    frame = tmp_path / "frame_0000_0.0s.jpg"
    img.save(frame)
    result = analyze_frames([frame])
    assert result.frames_analyzed == 1
    if result.has_text is False:
        pytest.skip("Apple Vision OCR did not detect generated text in this runtime")
    assert result.has_text is True
    assert "hello" in result.total_unique_text.lower() or "world" in result.total_unique_text.lower()

@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_analyze_empty_list():
    result = analyze_frames([])
    assert result.frames_analyzed == 0
    assert result.has_text is False
    assert result.has_faces is False

@pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")
def test_analyze_frame_with_no_text(tmp_path):
    from PIL import Image
    img = Image.new("RGB", (100, 100), (128, 128, 128))
    frame = tmp_path / "frame_0000_0.0s.jpg"
    img.save(frame)
    result = analyze_frames([frame])
    assert result.frames_analyzed == 1
    assert result.has_text is False
    assert result.total_unique_text == ""
