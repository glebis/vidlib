import json
from unittest.mock import patch, MagicMock
from vidlib.llm_helper import suggest_type_and_slug, generate_description

@patch("vidlib.llm_helper._run_llm")
def test_suggest_type_and_slug_parses_json(mock_llm):
    mock_llm.return_value = '{"type": "reel", "slug": "linkedin-tips"}'
    result = suggest_type_and_slug("riverside_linkedin_tips.mp4", {"duration_secs": 30, "width": 1080, "height": 1920})
    assert result["type"] == "reel"
    assert result["slug"] == "linkedin-tips"

@patch("vidlib.llm_helper._run_llm")
def test_suggest_fallback_on_llm_failure(mock_llm):
    mock_llm.return_value = None
    result = suggest_type_and_slug("some_video.mp4", {"duration_secs": 30})
    assert result["type"] is None
    assert result["slug"] == "some-video"

@patch("vidlib.llm_helper._run_llm")
def test_suggest_fallback_on_bad_json(mock_llm):
    mock_llm.return_value = "not json at all"
    result = suggest_type_and_slug("test.mp4", {})
    assert result["type"] is None

@patch("vidlib.llm_helper._run_llm")
def test_generate_description_from_transcript(mock_llm):
    mock_llm.return_value = "A discussion about AI tools for content creators."
    result = generate_description(transcript="Today we're going to talk about AI tools...")
    assert result == "A discussion about AI tools for content creators."

@patch("vidlib.llm_helper._run_llm")
def test_generate_description_fallback(mock_llm):
    mock_llm.return_value = None
    result = generate_description(transcript="some text")
    assert result is None
