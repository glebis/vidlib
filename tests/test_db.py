import sqlite3
from pathlib import Path
from vidlib.db import init_db, insert_video, get_video, search_videos, update_video, delete_video, get_stats


def test_init_db_creates_tables(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]
    assert "videos" in tables
    assert "videos_fts" in tables
    conn.close()


def test_init_db_creates_indexes(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'")
    indexes = {row[0] for row in cursor.fetchall()}
    assert "idx_videos_type" in indexes
    assert "idx_videos_date" in indexes
    assert "idx_videos_sha256" in indexes
    conn.close()


def test_insert_and_get_video(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    video_id = insert_video(conn, {
        "filename": "20260510-reel-linkedin-ai.mp4",
        "original_name": "riverside_linkedin.mp4",
        "type": "reel",
        "slug": "linkedin-ai",
        "date": "2026-05-10",
        "description": "AI tools for LinkedIn",
        "duration_secs": 45.2,
        "width": 1080,
        "height": 1920,
        "codec": "h264",
        "filesize": 5000000,
        "local_path": "/tmp/videos/20260510-reel-linkedin-ai.mp4",
        "tags": '["ai", "linkedin"]',
        "people": '["@Alice-Smith"]',
        "source": "riverside",
        "sha256": "abc123",
    })
    assert video_id == 1
    video = get_video(conn, video_id)
    assert video["filename"] == "20260510-reel-linkedin-ai.mp4"
    assert video["type"] == "reel"
    assert video["duration_secs"] == 45.2
    conn.close()


def test_insert_duplicate_sha256_raises(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    base = {
        "filename": "20260510-reel-a.mp4",
        "type": "reel",
        "slug": "a",
        "date": "2026-05-10",
        "sha256": "samehash",
    }
    insert_video(conn, base)
    import pytest
    with pytest.raises(ValueError, match="Duplicate video"):
        insert_video(conn, {**base, "filename": "20260510-reel-b.mp4", "slug": "b"})
    conn.close()


def test_insert_invalid_type_raises(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    import pytest
    with pytest.raises(sqlite3.IntegrityError):
        insert_video(conn, {
            "filename": "20260510-vlog-test.mp4",
            "type": "vlog",
            "slug": "test",
            "date": "2026-05-10",
        })
    conn.close()


def test_fts_search(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    insert_video(conn, {
        "filename": "20260510-meeting-jen.mp4",
        "type": "meeting",
        "slug": "jen-call",
        "date": "2026-05-10",
        "description": "Weekly sync with Jen about product roadmap",
        "people": '["@Bob-Jones"]',
        "sha256": "hash1",
    })
    insert_video(conn, {
        "filename": "20260511-reel-cooking.mp4",
        "type": "reel",
        "slug": "cooking",
        "date": "2026-05-11",
        "description": "Making pasta from scratch",
        "sha256": "hash2",
    })
    results = search_videos(conn, "Jen")
    assert len(results) == 1
    assert results[0]["slug"] == "jen-call"
    results = search_videos(conn, "roadmap")
    assert len(results) == 1
    results = search_videos(conn, "pasta")
    assert len(results) == 1
    assert results[0]["slug"] == "cooking"
    conn.close()


def test_search_with_type_filter(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    insert_video(conn, {
        "filename": "20260510-meeting-jen.mp4",
        "type": "meeting",
        "slug": "jen-call",
        "date": "2026-05-10",
        "description": "Weekly sync with Jen",
        "sha256": "hash1",
    })
    insert_video(conn, {
        "filename": "20260510-reel-jen-tips.mp4",
        "type": "reel",
        "slug": "jen-tips",
        "date": "2026-05-10",
        "description": "Tips from Jen on content",
        "sha256": "hash2",
    })
    results = search_videos(conn, "Jen", type_filter="meeting")
    assert len(results) == 1
    assert results[0]["type"] == "meeting"
    conn.close()


def test_update_video(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-reel-test.mp4",
        "type": "reel",
        "slug": "test",
        "date": "2026-05-10",
        "sha256": "hash1",
    })
    update_video(conn, vid, {"description": "Updated description", "tags": '["new-tag"]'})
    video = get_video(conn, vid)
    assert video["description"] == "Updated description"
    assert video["tags"] == '["new-tag"]'
    conn.close()


def test_update_video_fts_reindexes(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-reel-test.mp4",
        "type": "reel",
        "slug": "test",
        "date": "2026-05-10",
        "description": "Original description",
        "sha256": "hash1",
    })
    assert len(search_videos(conn, "Original")) == 1
    update_video(conn, vid, {"description": "Completely new text"})
    assert len(search_videos(conn, "Original")) == 0
    assert len(search_videos(conn, "Completely new")) == 1
    conn.close()


def test_delete_video(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-reel-test.mp4",
        "type": "reel",
        "slug": "test",
        "date": "2026-05-10",
        "sha256": "hash1",
    })
    delete_video(conn, vid)
    assert get_video(conn, vid) is None
    conn.close()


def test_get_stats(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    insert_video(conn, {
        "filename": "20260510-reel-a.mp4",
        "type": "reel",
        "slug": "a",
        "date": "2026-05-10",
        "filesize": 1000,
        "duration_secs": 30.0,
        "sha256": "h1",
    })
    insert_video(conn, {
        "filename": "20260510-meeting-b.mp4",
        "type": "meeting",
        "slug": "b",
        "date": "2026-05-10",
        "filesize": 2000,
        "duration_secs": 60.0,
        "remote_path": "Videos/2026/meetings/20260510-meeting-b.mp4",
        "sha256": "h2",
    })
    stats = get_stats(conn)
    assert stats["total_count"] == 2
    assert stats["total_size"] == 3000
    assert stats["by_type"]["reel"]["count"] == 1
    assert stats["by_type"]["meeting"]["count"] == 1
    assert stats["synced_count"] == 1
    assert stats["local_only_count"] == 1
    conn.close()


def test_schema_version_table_exists(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'")
    assert cursor.fetchone() is not None
    conn.close()


def test_schema_version_is_current(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    conn.close()


def test_migration_adds_transcript_columns(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(videos)").fetchall()}
    assert "segments" in cols
    assert "transcript_backend" in cols
    assert "transcribed_at" in cols
    conn.close()


def test_migration_is_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    conn.close()
    conn = init_db(db_path)
    version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    conn.close()


def test_insert_video_with_segments(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-talk-test.mp4",
        "type": "talk",
        "slug": "test",
        "date": "2026-05-10",
        "transcript": "Hello world",
        "segments": '[{"start": 0.0, "end": 1.5, "text": "Hello world"}]',
        "transcript_backend": "mlx:whisper-large-v3-turbo",
        "transcribed_at": "2026-05-10T12:00:00",
        "sha256": "seghash",
    })
    video = get_video(conn, vid)
    assert video["segments"] is not None
    assert video["transcript_backend"] == "mlx:whisper-large-v3-turbo"
    assert video["transcribed_at"] == "2026-05-10T12:00:00"
    conn.close()


def test_migration_v3_adds_vision_columns(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(videos)").fetchall()}
    assert "vision_summary" in cols
    assert "vision_type" in cols
    assert "vision_topics" in cols
    assert "ocr_text" in cols
    assert "face_count" in cols
    assert "vision_backend" in cols
    assert "analyzed_at" in cols
    assert "vision_raw" in cols
    conn.close()


def test_schema_version_is_3(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    version = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
    assert version == 3
    conn.close()


def test_fts_includes_ocr_and_vision(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-demo-ocr-test.mp4",
        "type": "demo",
        "slug": "ocr-test",
        "date": "2026-05-10",
        "sha256": "visionhash1",
    })
    update_video(conn, vid, {
        "ocr_text": "Welcome to the dashboard tutorial",
        "vision_summary": "Screen recording showing a data dashboard",
    })
    results = search_videos(conn, "dashboard")
    assert len(results) == 1
    assert results[0]["id"] == vid
    conn.close()


def test_insert_video_with_vision_fields(tmp_path):
    db_path = tmp_path / "test.db"
    conn = init_db(db_path)
    vid = insert_video(conn, {
        "filename": "20260510-talk-vision.mp4",
        "type": "talk",
        "slug": "vision",
        "date": "2026-05-10",
        "vision_summary": "A presentation about AI",
        "vision_type": "presentation",
        "vision_topics": '["AI", "machine learning"]',
        "ocr_text": "Slide 1: Introduction to AI",
        "face_count": 1,
        "vision_backend": "ollama:qwen2.5vl:3b",
        "analyzed_at": "2026-05-10T15:00:00",
        "vision_raw": '{"frames_sent": 8}',
        "sha256": "visionhash2",
    })
    video = get_video(conn, vid)
    assert video["vision_summary"] == "A presentation about AI"
    assert video["vision_type"] == "presentation"
    assert video["face_count"] == 1
    assert video["vision_raw"] == '{"frames_sent": 8}'
    conn.close()
