import sqlite3
from pathlib import Path

VALID_TYPES = ("reel", "demo", "meeting", "talk", "tutorial", "personal", "interview", "instruction")

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  filename      TEXT NOT NULL UNIQUE,
  original_name TEXT,
  type          TEXT NOT NULL CHECK(type IN ('reel','demo','meeting','talk','tutorial','personal','interview','instruction')),
  slug          TEXT NOT NULL,
  date          TEXT NOT NULL,
  description   TEXT,
  duration_secs REAL,
  width         INTEGER,
  height        INTEGER,
  codec         TEXT,
  filesize      INTEGER,
  local_path    TEXT,
  remote_path   TEXT,
  transcript    TEXT,
  tags          TEXT DEFAULT '[]',
  people        TEXT DEFAULT '[]',
  source        TEXT,
  subtitles     TEXT DEFAULT '[]',
  sha256        TEXT,
  segments        TEXT,
  transcript_backend TEXT,
  transcribed_at  TEXT,
  vision_summary  TEXT,
  vision_type     TEXT,
  vision_topics   TEXT,
  ocr_text        TEXT,
  face_count      INTEGER,
  vision_backend  TEXT,
  analyzed_at     TEXT,
  vision_raw      TEXT,
  created_at    TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  updated_at    TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE VIRTUAL TABLE IF NOT EXISTS videos_fts USING fts5(
  description, transcript, tags, people, ocr_text, vision_summary,
  content='videos',
  content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS videos_ai AFTER INSERT ON videos BEGIN
  INSERT INTO videos_fts(rowid, description, transcript, tags, people, ocr_text, vision_summary)
  VALUES (new.id, new.description, new.transcript, new.tags, new.people, new.ocr_text, new.vision_summary);
END;

CREATE TRIGGER IF NOT EXISTS videos_ad AFTER DELETE ON videos BEGIN
  INSERT INTO videos_fts(videos_fts, rowid, description, transcript, tags, people, ocr_text, vision_summary)
  VALUES ('delete', old.id, old.description, old.transcript, old.tags, old.people, old.ocr_text, old.vision_summary);
END;

CREATE TRIGGER IF NOT EXISTS videos_au AFTER UPDATE ON videos BEGIN
  INSERT INTO videos_fts(videos_fts, rowid, description, transcript, tags, people, ocr_text, vision_summary)
  VALUES ('delete', old.id, old.description, old.transcript, old.tags, old.people, old.ocr_text, old.vision_summary);
  INSERT INTO videos_fts(rowid, description, transcript, tags, people, ocr_text, vision_summary)
  VALUES (new.id, new.description, new.transcript, new.tags, new.people, new.ocr_text, new.vision_summary);
END;

CREATE INDEX IF NOT EXISTS idx_videos_type ON videos(type);
CREATE INDEX IF NOT EXISTS idx_videos_date ON videos(date);
CREATE INDEX IF NOT EXISTS idx_videos_sha256 ON videos(sha256);
"""

MIGRATIONS = {
    1: "",  # v1 = original schema
    2: """
        ALTER TABLE videos ADD COLUMN segments TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN transcript_backend TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN transcribed_at TEXT DEFAULT NULL;
    """,
    3: """
        ALTER TABLE videos ADD COLUMN vision_summary TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN vision_type TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN vision_topics TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN ocr_text TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN face_count INTEGER DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN vision_backend TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN analyzed_at TEXT DEFAULT NULL;
        ALTER TABLE videos ADD COLUMN vision_raw TEXT DEFAULT NULL;

        DROP TRIGGER IF EXISTS videos_ai;
        DROP TRIGGER IF EXISTS videos_ad;
        DROP TRIGGER IF EXISTS videos_au;
        INSERT INTO videos_fts(videos_fts) VALUES('rebuild');
        DROP TABLE IF EXISTS videos_fts;

        CREATE VIRTUAL TABLE videos_fts USING fts5(
            description, transcript, tags, people, ocr_text, vision_summary,
            content='videos',
            content_rowid='id'
        );

        CREATE TRIGGER videos_ai AFTER INSERT ON videos BEGIN
            INSERT INTO videos_fts(rowid, description, transcript, tags, people, ocr_text, vision_summary)
            VALUES (new.id, new.description, new.transcript, new.tags, new.people, new.ocr_text, new.vision_summary);
        END;

        CREATE TRIGGER videos_ad AFTER DELETE ON videos BEGIN
            INSERT INTO videos_fts(videos_fts, rowid, description, transcript, tags, people, ocr_text, vision_summary)
            VALUES ('delete', old.id, old.description, old.transcript, old.tags, old.people, old.ocr_text, old.vision_summary);
        END;

        CREATE TRIGGER videos_au AFTER UPDATE ON videos BEGIN
            INSERT INTO videos_fts(videos_fts, rowid, description, transcript, tags, people, ocr_text, vision_summary)
            VALUES ('delete', old.id, old.description, old.transcript, old.tags, old.people, old.ocr_text, old.vision_summary);
            INSERT INTO videos_fts(rowid, description, transcript, tags, people, ocr_text, vision_summary)
            VALUES (new.id, new.description, new.transcript, new.tags, new.people, new.ocr_text, new.vision_summary);
        END;

        INSERT INTO videos_fts(videos_fts) VALUES('rebuild');
    """,
}


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
        )
    """)
    current = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] or 0
    if current == 0:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(videos)").fetchall()}
        if "vision_raw" in cols:
            # New DB: SCHEMA already includes all columns, mark all versions applied
            for v in sorted(MIGRATIONS.keys()):
                conn.execute("INSERT OR IGNORE INTO schema_version (version) VALUES (?)", (v,))
            conn.commit()
            return conn
        else:
            # Old DB: v1 schema, needs migration
            conn.execute("INSERT OR IGNORE INTO schema_version (version) VALUES (?)", (1,))
            current = 1
    for version in sorted(MIGRATIONS.keys()):
        if version > current and MIGRATIONS[version]:
            conn.executescript(MIGRATIONS[version])
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))
    conn.commit()
    return conn


def _row_to_dict(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return dict(row)


def insert_video(conn: sqlite3.Connection, data: dict) -> int:
    if data.get("sha256"):
        existing = conn.execute(
            "SELECT id, filename FROM videos WHERE sha256 = ?", (data["sha256"],)
        ).fetchone()
        if existing:
            raise ValueError(
                f"Duplicate video detected (sha256 match: id={existing['id']}, "
                f"filename={existing['filename']})"
            )

    columns = [
        "filename", "original_name", "type", "slug", "date", "description",
        "duration_secs", "width", "height", "codec", "filesize", "local_path",
        "remote_path", "transcript", "tags", "people", "source", "subtitles", "sha256",
        "segments", "transcript_backend", "transcribed_at",
        "vision_summary", "vision_type", "vision_topics", "ocr_text",
        "face_count", "vision_backend", "analyzed_at", "vision_raw",
    ]
    present = {k: v for k, v in data.items() if k in columns and v is not None}
    cols = ", ".join(present.keys())
    placeholders = ", ".join("?" for _ in present)
    values = list(present.values())

    cursor = conn.execute(f"INSERT INTO videos ({cols}) VALUES ({placeholders})", values)
    conn.commit()
    return cursor.lastrowid


def get_video(conn: sqlite3.Connection, video_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
    return _row_to_dict(row)


def get_video_by_filename(conn: sqlite3.Connection, filename: str) -> dict | None:
    row = conn.execute("SELECT * FROM videos WHERE filename = ?", (filename,)).fetchone()
    return _row_to_dict(row)


def search_videos(
    conn: sqlite3.Connection,
    query: str,
    type_filter: str | None = None,
    year_filter: str | None = None,
    source_filter: str | None = None,
    person_filter: str | None = None,
    tag_filter: str | None = None,
    limit: int = 50,
) -> list[dict]:
    sql = """
        SELECT v.* FROM videos v
        JOIN videos_fts fts ON v.id = fts.rowid
        WHERE videos_fts MATCH ?
    """
    params: list = [query]

    if type_filter:
        sql += " AND v.type = ?"
        params.append(type_filter)
    if year_filter:
        sql += " AND v.date LIKE ?"
        params.append(f"{year_filter}-%")
    if source_filter:
        sql += " AND v.source = ?"
        params.append(source_filter)
    if person_filter:
        sql += " AND v.people LIKE ?"
        params.append(f"%{person_filter}%")
    if tag_filter:
        sql += " AND v.tags LIKE ?"
        params.append(f"%{tag_filter}%")

    sql += " ORDER BY rank LIMIT ?"
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    return [_row_to_dict(r) for r in rows]


def update_video(conn: sqlite3.Connection, video_id: int, data: dict) -> None:
    allowed = {
        "filename", "type", "slug", "date", "description", "local_path",
        "remote_path", "transcript", "tags", "people", "source", "subtitles",
        "segments", "transcript_backend", "transcribed_at",
        "vision_summary", "vision_type", "vision_topics", "ocr_text",
        "face_count", "vision_backend", "analyzed_at", "vision_raw",
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values())
    values.append(video_id)
    conn.execute(
        f"UPDATE videos SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%S','now') WHERE id = ?",
        values,
    )
    conn.commit()


def delete_video(conn: sqlite3.Connection, video_id: int) -> None:
    conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))
    conn.commit()


def get_stats(conn: sqlite3.Connection) -> dict:
    total = conn.execute("SELECT COUNT(*), COALESCE(SUM(filesize),0), COALESCE(SUM(duration_secs),0) FROM videos").fetchone()
    by_type_rows = conn.execute(
        "SELECT type, COUNT(*) as cnt, COALESCE(SUM(filesize),0) as sz, COALESCE(SUM(duration_secs),0) as dur FROM videos GROUP BY type"
    ).fetchall()
    synced = conn.execute("SELECT COUNT(*) FROM videos WHERE remote_path IS NOT NULL").fetchone()[0]
    local_only = conn.execute("SELECT COUNT(*) FROM videos WHERE remote_path IS NULL").fetchone()[0]

    by_type = {}
    for row in by_type_rows:
        by_type[row[0]] = {"count": row[1], "size": row[2], "duration": row[3]}

    return {
        "total_count": total[0],
        "total_size": total[1],
        "total_duration": total[2],
        "by_type": by_type,
        "synced_count": synced,
        "local_only_count": local_only,
    }
