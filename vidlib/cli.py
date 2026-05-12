import os
import shutil
import tempfile
import json as json_mod
from pathlib import Path
import click
from vidlib.db import init_db, insert_video, get_video, get_video_by_filename
from vidlib.probe import probe_file
from vidlib.naming import generate_filename, extract_date_from_name, sanitize_slug
from vidlib.hasher import hash_file
from vidlib.output import format_response, format_error, format_table
from vidlib.llm_helper import suggest_type_and_slug, generate_description

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv"}

def get_db():
    db_path = Path(os.environ.get("VIDLIB_DB", str(Path.home() / ".vidlib" / "catalogue.db")))
    return init_db(db_path)


@click.group()
@click.option("--json/--human", "json_output", default=True, help="JSON (default) or human-readable output")
@click.pass_context
def cli(ctx, json_output):
    """vidlib — personal video catalogue"""
    ctx.ensure_object(dict)
    ctx.obj["json"] = json_output


@cli.command()
@click.argument("path")
@click.pass_context
def scan(ctx, path):
    """Probe video files and suggest names."""
    p = Path(path)
    files = [p] if p.is_file() else sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTENSIONS)
    results = []
    for f in files:
        meta = probe_file(f)
        if meta is None:
            continue
        date = extract_date_from_name(f.name)
        meta["original_name"] = f.name
        meta["suggested_date"] = date
        meta["path"] = str(f)
        results.append(meta)
    click.echo(format_response("scan", results))


@cli.command()
@click.argument("path")
@click.option("--type", "video_type", type=click.Choice(
    ["reel", "demo", "meeting", "talk", "tutorial", "personal", "interview", "instruction"]))
@click.option("--slug")
@click.option("--tags", default=None, help="Comma-separated tags")
@click.option("--people", default=None, help="Comma-separated @Names")
@click.option("--description", default=None)
@click.option("--source", default=None)
@click.option("--date", default=None, help="YYYY-MM-DD")
@click.option("--no-rename", is_flag=True, help="Keep original filename")
@click.option("--no-llm", is_flag=True, help="Skip LLM suggestions")
@click.option("--transcribe", is_flag=True, help="Transcribe via Groq Whisper")
@click.option("--analyze", "run_analyze", is_flag=True, help="Analyze vision after adding")
@click.pass_context
def add(ctx, path, video_type, slug, tags, people, description, source, date, no_rename, no_llm, transcribe, run_analyze):
    """Catalogue a video file."""
    p = Path(path)
    if not p.exists():
        click.echo(format_error("add", f"File not found: {path}"))
        ctx.exit(1)
        return

    meta = probe_file(p)
    if meta is None:
        click.echo(format_error("add", f"Could not read video metadata: {path}"))
        ctx.exit(1)
        return

    file_hash = hash_file(p)
    conn = get_db()

    if not date:
        date = extract_date_from_name(p.name)
        if not date and meta.get("creation_time"):
            date = meta["creation_time"][:10]
        if not date:
            from datetime import datetime
            date = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")

    if not video_type or not slug:
        if not no_llm:
            suggestion = suggest_type_and_slug(p.name, meta)
            if not video_type:
                video_type = suggestion.get("type") or "personal"
            if not slug:
                slug = suggestion.get("slug") or sanitize_slug(p.stem)
        else:
            if not video_type:
                video_type = "personal"
            if not slug:
                slug = sanitize_slug(p.stem)

    if not description and not no_llm:
        description = generate_description(filename=p.name, metadata=meta)

    ext = p.suffix
    new_filename = p.name if no_rename else generate_filename(date, video_type, slug, ext)

    original_name = p.name
    if not no_rename:
        new_path = p.parent / new_filename
        local_path = str(new_path)
    else:
        local_path = str(p)

    import json as json_mod
    tags_json = json_mod.dumps([t.strip() for t in tags.split(",")]) if tags else "[]"
    people_json = json_mod.dumps([pp.strip() for pp in people.split(",")]) if people else "[]"

    try:
        video_id = insert_video(conn, {
            "filename": new_filename,
            "original_name": original_name,
            "type": video_type,
            "slug": slug,
            "date": date,
            "description": description,
            "duration_secs": meta.get("duration_secs"),
            "width": meta.get("width"),
            "height": meta.get("height"),
            "codec": meta.get("codec"),
            "filesize": meta.get("filesize"),
            "local_path": local_path,
            "tags": tags_json,
            "people": people_json,
            "source": source,
            "sha256": file_hash,
        })
    except ValueError as e:
        click.echo(format_error("add", str(e)))
        conn.close()
        ctx.exit(1)
        return
    if not no_rename:
        shutil.move(str(p), str(new_path))

    record = get_video(conn, video_id)
    conn.close()

    warnings = []
    if not description:
        warnings.append("No description generated")
    click.echo(format_response("add", record, warnings=warnings))

    if transcribe:
        ctx.invoke(transcribe_cmd, identifier=str(video_id), backend=None)

    if run_analyze:
        ctx.invoke(analyze_cmd, identifier=str(video_id), backend=None, max_frames=None, no_apple_vision=False)


def _get_config_path() -> Path:
    return Path(os.environ.get("VIDLIB_CONFIG", str(Path.home() / ".vidlib" / "config.toml")))


def _load_backend_module(backend: str):
    """Return the backend module or None if unknown."""
    if backend == "mlx":
        from vidlib.transcribe import mlx as mlx_mod
        return mlx_mod
    elif backend == "groq":
        from vidlib.transcribe import groq as groq_mod
        return groq_mod
    return None


@cli.command("transcribe")
@click.argument("identifier")
@click.option("--backend", default=None, help="Backend: mlx or groq")
@click.option("--language", default=None)
@click.option("--model", default=None)
@click.pass_context
def transcribe_cmd(ctx, identifier, backend, language, model):
    """Transcribe a video by ID or file path."""
    from vidlib.config import load_config
    from vidlib.transcribe.base import TranscribeRequest
    from vidlib.transcribe import audio as audio_mod

    cfg = load_config(_get_config_path())
    transcribe_cfg = cfg.get("transcribe", {})

    # Resolve backend
    if not backend:
        backend = transcribe_cfg.get("default_backend", "mlx")

    backend_mod = _load_backend_module(backend)
    if backend_mod is None:
        click.echo(format_error("transcribe", f"Unknown backend: {backend}"))
        ctx.exit(1)
        return

    if not backend_mod.check_runtime():
        click.echo(format_error("transcribe", f"Backend '{backend}' is not available (missing deps or API key)"))
        ctx.exit(1)
        return

    # Resolve model
    backend_cfg = transcribe_cfg.get(backend, {})
    model_name = model or backend_cfg.get("model") or backend_mod.default_model()
    model_path = backend_cfg.get("model_path")

    model_status = backend_mod.check_model(model_name, model_path)
    if not model_status.installed:
        click.echo(format_error("transcribe", f"Model '{model_name}' not installed for backend '{backend}'"))
        ctx.exit(1)
        return

    # Determine source: numeric = DB lookup, else treat as file path
    is_db_lookup = identifier.isdigit()
    if is_db_lookup:
        conn = get_db()
        record = get_video(conn, int(identifier))
        conn.close()
        if record is None:
            click.echo(format_error("transcribe", f"Video not found: {identifier}"))
            ctx.exit(1)
            return
        video_path = Path(record["local_path"])
    else:
        video_path = Path(identifier)
        if not video_path.exists():
            click.echo(format_error("transcribe", f"File not found: {identifier}"))
            ctx.exit(1)
            return

    # Extract audio to temp dir
    fmt = "wav" if backend == "mlx" else "mp3"
    with tempfile.TemporaryDirectory() as tmp_dir:
        if backend == "groq":
            chunk_minutes = backend_cfg.get("chunk_minutes", 20)
            audio_chunks = audio_mod.extract_audio_chunked(video_path, Path(tmp_dir), chunk_minutes=chunk_minutes, format=fmt)
            audio_path = Path(tmp_dir) / f"{video_path.stem}.{fmt}"
            audio_ok = bool(audio_chunks)
        else:
            audio_path = audio_mod.extract_audio(video_path, Path(tmp_dir), format=fmt)
            audio_ok = audio_path is not None and audio_path.exists()
        if not audio_ok:
            click.echo(format_error("transcribe", "Audio extraction failed"))
            ctx.exit(1)
            return

        request = TranscribeRequest(
            audio_path=audio_path,
            language=language,
            model=model_name,
            model_path=model_path,
        )
        result = backend_mod.transcribe(request)

    transcript_backend_str = f"{backend}:{result.model}"

    if is_db_lookup:
        from vidlib.db import update_video
        from datetime import datetime
        conn = get_db()
        update_video(conn, int(identifier), {
            "transcript": result.text,
            "segments": result.segments_json(),
            "transcript_backend": transcript_backend_str,
            "transcribed_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        })
        record = get_video(conn, int(identifier))
        conn.close()
        data = {
            "id": record["id"],
            "transcript": result.text,
            "transcript_backend": transcript_backend_str,
            "duration_secs": result.duration_secs,
            "language": result.language,
        }
        click.echo(format_response("transcribe", data))
    else:
        # Path mode: return raw transcript result
        click.echo(format_response("transcribe", result.to_dict()))


def _load_vision_backend_module(backend: str):
    """Return the vision VLM backend module or None if unknown."""
    if backend == "ollama":
        from vidlib.vision import ollama_vlm
        return ollama_vlm
    elif backend == "gemini":
        from vidlib.vision import gemini_vlm
        return gemini_vlm
    return None


@cli.command("analyze")
@click.argument("identifier")
@click.option("--backend", default=None, help="Vision backend: ollama or gemini")
@click.option("--frames", "max_frames", type=int, default=None, help="Max keyframes to extract")
@click.option("--no-apple-vision", is_flag=True, help="Skip Apple Vision OCR/face analysis")
@click.pass_context
def analyze_cmd(ctx, identifier, backend, max_frames, no_apple_vision):
    """Analyze a video with vision AI by ID or file path."""
    from vidlib.config import load_config
    from vidlib.vision import keyframes as keyframes_mod
    from vidlib.vision import apple_vision as apple_vision_mod
    from vidlib.vision import select as select_mod

    cfg = load_config(_get_config_path())
    vision_cfg = cfg.get("vision", {})
    if not backend:
        backend = vision_cfg.get("default_backend", "ollama")
    backend_cfg = vision_cfg.get(backend, {})
    if max_frames is None:
        max_frames = vision_cfg.get("max_frames")

    # Resolve vision backend
    backend_mod = _load_vision_backend_module(backend)
    if backend_mod is None:
        click.echo(format_error("analyze", f"Unknown backend: {backend}"))
        ctx.exit(1)
        return

    host = backend_cfg.get("host") if backend == "ollama" else None
    runtime_ok = backend_mod.check_runtime(host) if host else backend_mod.check_runtime()
    if not runtime_ok:
        click.echo(format_error("analyze", f"Vision backend '{backend}' is not available"))
        ctx.exit(1)
        return

    model_name = backend_cfg.get("model") or backend_mod.default_model()
    model_status = backend_mod.check_model(model_name, host) if host else backend_mod.check_model(model_name)
    if not model_status.installed:
        click.echo(format_error("analyze", f"Model '{model_name}' not installed for backend '{backend}'"))
        ctx.exit(1)
        return

    # Determine source: numeric = DB lookup, else treat as file path
    is_db_lookup = identifier.isdigit()
    if is_db_lookup:
        conn = get_db()
        record = get_video(conn, int(identifier))
        conn.close()
        if record is None:
            click.echo(format_error("analyze", f"Video not found: {identifier}"))
            ctx.exit(1)
            return
        video_path = Path(record["local_path"])
    else:
        video_path = Path(identifier)
        if not video_path.exists():
            click.echo(format_error("analyze", f"File not found: {identifier}"))
            ctx.exit(1)
            return

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        # Extract keyframes
        frames = keyframes_mod.extract_keyframes(video_path, tmp_path, max_frames=max_frames)
        if not frames:
            click.echo(format_error("analyze", "Keyframe extraction produced no frames"))
            ctx.exit(1)
            return

        # Run Apple Vision for OCR + face detection
        apple_result = None
        if not no_apple_vision:
            apple_result = apple_vision_mod.analyze_frames(frames)
            # Select representative frames based on Apple Vision analysis
            if apple_result and apple_result.frame_analyses:
                selected_analyses = select_mod.select_representative_frames(
                    apple_result.frame_analyses, max_frames=8
                )
                frames = [Path(fa.path) for fa in selected_analyses if Path(fa.path).exists()]
                if not frames:
                    # Fallback: all frames if paths don't resolve
                    frames = keyframes_mod.extract_keyframes(video_path, tmp_path, max_frames=8)

        # Build context string for VLM prompt
        context_parts = []
        if apple_result:
            if apple_result.has_text:
                context_parts.append(f"OCR text detected: {apple_result.total_unique_text[:500]}")
            if apple_result.has_faces:
                context_parts.append(f"Faces detected (max {apple_result.max_face_count} in one frame)")
        context = " | ".join(context_parts) if context_parts else "No additional context"

        # Call VLM
        if host:
            description = backend_mod.describe(frames, context=context, model=model_name, host=host)
        else:
            description = backend_mod.describe(frames, context=context, model=model_name)

    # Build result dict
    result_data = {
        "vision_summary": description.summary,
        "vision_type": description.video_type,
        "vision_topics": description.topics,
        "vision_backend": description.backend,
        "frames_sent": description.frames_sent,
        "people_description": description.people_description,
    }
    if apple_result:
        result_data["ocr_text"] = apple_result.total_unique_text
        result_data["face_count"] = apple_result.max_face_count
        result_data["has_text"] = apple_result.has_text
        result_data["has_faces"] = apple_result.has_faces

    # Store in DB if identifier was numeric
    if is_db_lookup:
        from vidlib.db import update_video
        from datetime import datetime
        conn = get_db()
        db_updates = {
            "vision_summary": description.summary,
            "vision_type": description.video_type,
            "vision_topics": json_mod.dumps(description.topics),
            "vision_backend": description.backend,
            "analyzed_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if apple_result:
            db_updates["ocr_text"] = apple_result.total_unique_text
            db_updates["face_count"] = apple_result.max_face_count
        update_video(conn, int(identifier), db_updates)
        record = get_video(conn, int(identifier))
        conn.close()
        result_data["id"] = record["id"]

    click.echo(format_response("analyze", result_data))


@cli.command()
@click.argument("identifier")
@click.pass_context
def info(ctx, identifier):
    """Show full record for a video."""
    conn = get_db()
    try:
        video_id = int(identifier)
        record = get_video(conn, video_id)
    except ValueError:
        record = get_video_by_filename(conn, identifier)
    conn.close()
    if record is None:
        click.echo(format_error("info", f"Video not found: {identifier}"))
        ctx.exit(1)
        return
    click.echo(format_response("info", record))


@cli.command()
@click.argument("query")
@click.option("--type", "type_filter")
@click.option("--year")
@click.option("--source")
@click.option("--person")
@click.option("--tag")
@click.option("--limit", default=50, type=int)
@click.pass_context
def search(ctx, query, type_filter, year, source, person, tag, limit):
    """Search the video catalogue."""
    from vidlib.db import search_videos
    conn = get_db()
    results = search_videos(conn, query, type_filter=type_filter, year_filter=year,
                            source_filter=source, person_filter=person, tag_filter=tag, limit=limit)
    conn.close()
    if ctx.obj["json"]:
        click.echo(format_response("search", results))
    else:
        click.echo(format_table(results))


@cli.command()
@click.argument("video_id", type=int)
@click.option("--tags")
@click.option("--people")
@click.option("--description")
@click.option("--type", "video_type")
@click.option("--slug")
@click.pass_context
def edit(ctx, video_id, tags, people, description, video_type, slug):
    """Update video metadata."""
    from vidlib.db import update_video
    import json as json_mod
    conn = get_db()
    record = get_video(conn, video_id)
    if not record:
        click.echo(format_error("edit", f"Video not found: {video_id}"))
        conn.close()
        ctx.exit(1)
        return
    updates = {}
    if description is not None:
        updates["description"] = description
    if tags is not None:
        updates["tags"] = json_mod.dumps([t.strip() for t in tags.split(",")])
    if people is not None:
        updates["people"] = json_mod.dumps([p.strip() for p in people.split(",")])
    if video_type is not None:
        updates["type"] = video_type
    if slug is not None:
        updates["slug"] = slug
    update_video(conn, video_id, updates)
    record = get_video(conn, video_id)
    conn.close()
    click.echo(format_response("edit", record))


@cli.command()
@click.pass_context
def stats(ctx):
    """Show catalogue statistics."""
    from vidlib.db import get_stats
    conn = get_db()
    s = get_stats(conn)
    conn.close()
    if ctx.obj["json"]:
        click.echo(format_response("stats", s))
    else:
        click.echo(f"Total: {s['total_count']} videos")
        click.echo(f"Synced: {s['synced_count']}  Local-only: {s['local_only_count']}")
        for t, info in s["by_type"].items():
            click.echo(f"  {t}: {info['count']} ({info['size']} bytes, {info['duration']:.0f}s)")


@cli.command()
@click.option("--id", "video_id", type=int, default=None)
@click.option("--all", "sync_all", is_flag=True)
@click.option("--dry-run", is_flag=True)
@click.pass_context
def sync(ctx, video_id, sync_all, dry_run):
    """Sync videos to remote storage via rsync/SSH."""
    from vidlib.sync import build_remote_path, sync_video
    from vidlib.db import update_video
    from vidlib.config import load_config, get_value

    cfg = load_config(_get_config_path())
    sync_cfg = cfg.get("sync", {})

    if not sync_cfg.get("enabled", False):
        click.echo(format_error("sync", "Sync not configured. Run: vidlib config --set sync.enabled=true && vidlib config --set sync.ssh_host=<host> && vidlib config --set sync.remote_base=<path>"))
        ctx.exit(1)
        return

    ssh_host = sync_cfg.get("ssh_host")
    remote_base = sync_cfg.get("remote_base", "Videos")

    if not ssh_host:
        click.echo(format_error("sync", "sync.ssh_host not set. Run: vidlib config --set sync.ssh_host=your-server"))
        ctx.exit(1)
        return

    conn = get_db()
    if video_id:
        records = [get_video(conn, video_id)]
        if records[0] is None:
            click.echo(format_error("sync", f"Video not found: {video_id}"))
            conn.close()
            ctx.exit(1)
            return
    elif sync_all:
        rows = conn.execute("SELECT * FROM videos WHERE remote_path IS NULL AND local_path IS NOT NULL").fetchall()
        records = [dict(r) for r in rows]
    else:
        click.echo(format_error("sync", "Specify --id N or --all"))
        conn.close()
        ctx.exit(1)
        return
    results = []
    for record in records:
        if record is None:
            continue
        remote = build_remote_path(record["date"], record["type"], record["filename"], remote_base=remote_base)
        result = sync_video(record["local_path"], remote, ssh_host=ssh_host, dry_run=dry_run)
        if result["success"] and not dry_run:
            update_video(conn, record["id"], {"remote_path": remote})
        results.append({"id": record["id"], "filename": record["filename"], **result})
    conn.close()
    click.echo(format_response("sync", results))


@cli.command("config")
@click.option("--show", is_flag=True, help="Show current configuration")
@click.option("--set", "set_value", default=None, metavar="KEY=VALUE", help="Set a config value (dotted key)")
@click.pass_context
def config_cmd(ctx, show, set_value):
    """Show or update vidlib configuration."""
    from vidlib.config import load_config, save_config, set_value as cfg_set_value

    config_path = _get_config_path()
    cfg = load_config(config_path)

    if set_value:
        if "=" not in set_value:
            click.echo(format_error("config", "Invalid format — use KEY=VALUE"))
            ctx.exit(1)
            return
        key, _, value = set_value.partition("=")
        parsed_value = _parse_config_value(value.strip())
        cfg_set_value(cfg, key.strip(), parsed_value)
        save_config(config_path, cfg)
        click.echo(format_response("config", {"key": key.strip(), "value": parsed_value}))
    elif show:
        click.echo(format_response("config", cfg))
    else:
        click.echo(format_response("config", cfg))


def _parse_config_value(value: str):
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


@cli.command()
@click.argument("folder")
@click.option("--no-llm", is_flag=True)
@click.option("--dry-run", is_flag=True, help="Preview only, don't add")
@click.pass_context
def batch(ctx, folder, no_llm, dry_run):
    """Scan a folder of videos and suggest cataloguing."""
    folder_path = Path(folder)
    if not folder_path.is_dir():
        click.echo(format_error("batch", f"Not a directory: {folder}"))
        ctx.exit(1)
        return
    files = sorted(f for f in folder_path.iterdir() if f.suffix.lower() in VIDEO_EXTENSIONS)
    if not files:
        click.echo(format_error("batch", f"No video files found in {folder}"))
        ctx.exit(1)
        return
    scan_results = []
    for f in files:
        meta = probe_file(f)
        if meta is None:
            continue
        date = extract_date_from_name(f.name)
        if not date and meta.get("creation_time"):
            date = meta["creation_time"][:10]
        if not date:
            from datetime import datetime
            date = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d")
        if not no_llm:
            suggestion = suggest_type_and_slug(f.name, meta)
            video_type = suggestion.get("type") or "personal"
            slug_val = suggestion.get("slug") or sanitize_slug(f.stem)
        else:
            video_type = "personal"
            slug_val = sanitize_slug(f.stem)
        scan_results.append({
            "path": str(f),
            "original_name": f.name,
            "suggested_date": date,
            "suggested_type": video_type,
            "suggested_slug": slug_val,
            **meta,
        })
    click.echo(format_response("batch", scan_results))


@cli.group("models")
@click.pass_context
def models_group(ctx):
    """Manage transcription models."""
    ctx.ensure_object(dict)


@models_group.command("list")
@click.pass_context
def models_list(ctx):
    """List known models and their install status."""
    from vidlib.config import load_config
    from vidlib.transcribe import mlx as mlx_mod

    cfg = load_config(_get_config_path())
    transcribe_cfg = cfg.get("transcribe", {})

    entries = []
    # MLX backend
    mlx_cfg = transcribe_cfg.get("mlx", {})
    mlx_model = mlx_cfg.get("model", mlx_mod.DEFAULT_MODEL)
    mlx_model_path = mlx_cfg.get("model_path")
    mlx_status = mlx_mod.check_model(mlx_model, mlx_model_path)
    entries.append({
        "backend": "mlx",
        "model": mlx_status.name,
        "installed": mlx_status.installed,
        "path": mlx_status.path,
        "size_bytes": mlx_status.size_bytes,
    })

    click.echo(format_response("models list", entries))


@models_group.command("scan")
@click.pass_context
def models_scan(ctx):
    """Scan filesystem for installed models."""
    from vidlib.transcribe import mlx as mlx_mod

    found = []
    mlx_path = mlx_mod._find_model_path(mlx_mod.DEFAULT_MODEL)
    if mlx_path:
        found.append({"backend": "mlx", "model": mlx_mod.DEFAULT_MODEL, "path": mlx_path})

    click.echo(format_response("models scan", {"found": found, "count": len(found)}))


@models_group.command("install")
@click.argument("backend")
@click.option("--confirm", is_flag=True, help="Skip confirmation prompt (human mode)")
@click.pass_context
def models_install(ctx, backend, confirm):
    """Show install instructions for a backend's model."""
    from vidlib.config import load_config
    from vidlib.transcribe import mlx as mlx_mod

    cfg = load_config(_get_config_path())
    transcribe_cfg = cfg.get("transcribe", {})

    if backend == "mlx":
        model_name = transcribe_cfg.get("mlx", {}).get("model", mlx_mod.DEFAULT_MODEL)
        if confirm:
            try:
                from huggingface_hub import snapshot_download
                click.echo(json_mod.dumps({"status": "downloading", "command": "models install", "data": {"backend": "mlx", "model": model_name}}, indent=2), err=True)
                path = snapshot_download(model_name)
                click.echo(format_response("models install", {"backend": "mlx", "model": model_name, "path": path}))
            except Exception as e:
                click.echo(format_error("models install", f"Download failed: {e}"))
                ctx.exit(1)
        elif not ctx.obj["json"]:
            if click.confirm(f"Download {model_name} (~3GB)?"):
                from huggingface_hub import snapshot_download
                path = snapshot_download(model_name)
                click.echo(format_response("models install", {"backend": "mlx", "model": model_name, "path": path}))
            else:
                click.echo(format_response("models install", {"cancelled": True}))
        else:
            click.echo(json_mod.dumps({
                "status": "action_required",
                "command": "models install",
                "data": {"backend": "mlx", "model": model_name, "install_command": f"vidlib models install mlx --confirm"},
            }, indent=2))
    elif backend == "groq":
        click.echo(json_mod.dumps({
            "status": "action_required",
            "command": "models install",
            "data": {"backend": "groq", "install_command": "export GROQ_API_KEY=<your-key>", "note": "Cloud API — set env var"},
        }, indent=2))
    else:
        click.echo(format_error("models install", f"Unknown backend: {backend}"))
        ctx.exit(1)


@models_group.command("path")
@click.argument("backend")
@click.argument("path")
@click.pass_context
def models_path(ctx, backend, path):
    """Register a local model path for a backend."""
    from vidlib.config import load_config, save_config, set_value as cfg_set_value

    model_path = Path(path)
    if not model_path.exists() or not model_path.is_dir():
        click.echo(format_error("models path", f"Path does not exist or is not a directory: {path}"))
        ctx.exit(1)
        return

    config_path = _get_config_path()
    cfg = load_config(config_path)
    cfg_set_value(cfg, f"transcribe.{backend}.model_path", str(model_path))
    save_config(config_path, cfg)

    click.echo(format_response("models path", {"backend": backend, "path": str(model_path)}))


@cli.command()
@click.option("--format", "fmt", type=click.Choice(["json", "csv"]), default="json")
@click.option("--output", "output_path", default=None)
@click.pass_context
def export(ctx, fmt, output_path):
    """Export full catalogue."""
    import json as json_mod
    conn = get_db()
    rows = conn.execute("SELECT * FROM videos ORDER BY date DESC").fetchall()
    records = [dict(r) for r in rows]
    conn.close()
    if fmt == "json":
        content = json_mod.dumps(records, indent=2, default=str)
    else:
        import csv
        import io
        buf = io.StringIO()
        if records:
            writer = csv.DictWriter(buf, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        content = buf.getvalue()
    if output_path:
        Path(output_path).write_text(content)
        click.echo(format_response("export", {"path": output_path, "count": len(records)}))
    else:
        click.echo(content)
