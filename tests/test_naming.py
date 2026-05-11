from vidlib.naming import generate_filename, parse_filename, extract_date_from_name, sanitize_slug


def test_generate_filename():
    assert generate_filename("2026-05-10", "reel", "linkedin-ai", ".mp4") == "20260510-reel-linkedin-ai.mp4"

def test_generate_filename_webm():
    assert generate_filename("2026-01-15", "instruction", "prompt-eng", ".webm") == "20260115-instruction-prompt-eng.webm"

def test_parse_filename_valid():
    result = parse_filename("20260510-reel-linkedin-ai.mp4")
    assert result == {"date": "2026-05-10", "type": "reel", "slug": "linkedin-ai", "ext": ".mp4"}

def test_parse_filename_invalid():
    assert parse_filename("random_video.mp4") is None

def test_parse_filename_long_slug():
    result = parse_filename("20260510-meeting-gleb-jen-jeng-product-review.mp4")
    assert result["slug"] == "gleb-jen-jeng-product-review"
    assert result["type"] == "meeting"

def test_extract_date_from_recording_name():
    assert extract_date_from_name("Recording 20220422140323.webm") == "2022-04-22"

def test_extract_date_from_riverside_name():
    assert extract_date_from_name("riverside_integrating_apple health_dec 05, 2025.mp4") == "2025-12-05"

def test_extract_date_from_yyyymmdd_prefix():
    assert extract_date_from_name("20260510-something.mp4") == "2026-05-10"

def test_extract_date_no_match():
    assert extract_date_from_name("my_cool_video.mp4") is None

def test_sanitize_slug():
    assert sanitize_slug("LinkedIn AI Tools!") == "linkedin-ai-tools"

def test_sanitize_slug_long():
    long = "this-is-a-very-long-slug-that-exceeds-the-fifty-character-limit-by-quite-a-lot"
    result = sanitize_slug(long)
    assert len(result) <= 50
    assert not result.endswith("-")

def test_sanitize_slug_special_chars():
    assert sanitize_slug("Hello (World) — Test & More") == "hello-world-test-more"
