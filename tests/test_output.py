import json
from vidlib.output import format_response, format_error, format_table

def test_format_response_ok():
    result = format_response("add", {"id": 1, "filename": "test.mp4"})
    parsed = json.loads(result)
    assert parsed["status"] == "ok"
    assert parsed["command"] == "add"
    assert parsed["data"]["id"] == 1
    assert parsed["warnings"] == []

def test_format_response_with_warnings():
    result = format_response("add", {"id": 1}, warnings=["No transcript available"])
    parsed = json.loads(result)
    assert len(parsed["warnings"]) == 1

def test_format_error():
    result = format_error("add", "File not found")
    parsed = json.loads(result)
    assert parsed["status"] == "error"
    assert parsed["command"] == "add"
    assert parsed["error"] == "File not found"
    assert parsed["data"] is None

def test_format_table():
    videos = [
        {"id": 1, "filename": "20260510-reel-test.mp4", "type": "reel", "date": "2026-05-10", "duration_secs": 45.0, "filesize": 5000000},
        {"id": 2, "filename": "20260511-meeting-call.mp4", "type": "meeting", "date": "2026-05-11", "duration_secs": 3600.0, "filesize": 500000000},
    ]
    table = format_table(videos)
    assert "reel" in table
    assert "meeting" in table
    assert "20260510" in table
