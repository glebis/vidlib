import json
from pathlib import Path
from click.testing import CliRunner
from vidlib.cli import cli

FIXTURE = Path(__file__).parent / "fixtures" / "sample.mp4"


def test_scan_json_output():
    runner = CliRunner()
    result = runner.invoke(cli, ["scan", str(FIXTURE)])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert len(data["data"]) == 1
    assert data["data"][0]["width"] == 320


def test_add_creates_record(tmp_path):
    import shutil
    video = tmp_path / "test_video.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    result = runner.invoke(cli, [
        "add", str(video), "--type", "demo", "--slug", "test-clip",
        "--date", "2026-05-10", "--no-llm", "--json",
    ])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["status"] == "ok"
    assert data["data"]["filename"] == "20260510-demo-test-clip.mp4"
    assert (tmp_path / "20260510-demo-test-clip.mp4").exists()


def test_add_no_rename_flag(tmp_path):
    import shutil
    video = tmp_path / "keep_name.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    result = runner.invoke(cli, [
        "add", str(video), "--type", "personal", "--slug", "keep",
        "--date", "2026-05-10", "--no-rename", "--no-llm", "--json",
    ])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["data"]["original_name"] == "keep_name.mp4"
    assert (tmp_path / "keep_name.mp4").exists()


def test_add_duplicate_detection(tmp_path):
    import shutil
    v1 = tmp_path / "v1.mp4"
    v2 = tmp_path / "v2.mp4"
    shutil.copy(FIXTURE, v1)
    shutil.copy(FIXTURE, v2)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    runner.invoke(cli, ["add", str(v1), "--type", "demo", "--slug", "first", "--date", "2026-05-10", "--no-llm", "--json"])
    result = runner.invoke(cli, ["add", str(v2), "--type", "demo", "--slug", "second", "--date", "2026-05-10", "--no-llm", "--json"])
    data = json.loads(result.output)
    assert data["status"] == "error"
    assert "Duplicate" in data["error"]


def test_info_by_id(tmp_path):
    import shutil
    video = tmp_path / "info_test.mp4"
    shutil.copy(FIXTURE, video)
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    runner.invoke(cli, ["add", str(video), "--type", "reel", "--slug", "info-test", "--date", "2026-05-10", "--no-llm", "--json"])
    result = runner.invoke(cli, ["info", "1", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["data"]["type"] == "reel"


def _seed_db(tmp_path):
    """Helper: add two test videos and return runner."""
    import shutil
    runner = CliRunner(env={"VIDLIB_DB": str(tmp_path / "test.db")})
    for i, (name, vtype, slug, date) in enumerate([
        ("v1.mp4", "meeting", "jen-call", "2026-05-10"),
        ("v2.mp4", "reel", "cooking", "2026-05-11"),
    ]):
        video = tmp_path / name
        shutil.copy(FIXTURE, video)
        if i > 0:
            # make content distinct so sha256 duplicate check doesn't fire
            with open(video, "ab") as f:
                f.write(b"\x00" * (i * 8))
        runner.invoke(cli, ["add", str(video), "--type", vtype, "--slug", slug, "--date", date, "--no-llm", "--json"])
    return runner


def test_search_fts(tmp_path):
    runner = _seed_db(tmp_path)
    result = runner.invoke(cli, ["search", "jen", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"


def test_search_with_type_filter(tmp_path):
    runner = _seed_db(tmp_path)
    result = runner.invoke(cli, ["search", "jen", "--type", "reel", "--json"])
    data = json.loads(result.output)
    assert len(data["data"]) == 0


def test_edit_updates_fields(tmp_path):
    runner = _seed_db(tmp_path)
    result = runner.invoke(cli, ["edit", "1", "--description", "Updated desc", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "ok"
    result = runner.invoke(cli, ["info", "1", "--json"])
    info_data = json.loads(result.output)
    assert info_data["data"]["description"] == "Updated desc"


def test_stats(tmp_path):
    runner = _seed_db(tmp_path)
    result = runner.invoke(cli, ["stats", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["data"]["total_count"] == 2


def test_export_json(tmp_path):
    runner = _seed_db(tmp_path)
    out_file = tmp_path / "export.json"
    result = runner.invoke(cli, ["export", "--format", "json", "--output", str(out_file)])
    assert result.exit_code == 0
    exported = json.loads(out_file.read_text())
    assert len(exported) == 2
