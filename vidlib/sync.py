import subprocess
import shlex

TYPE_PLURAL = {
    "reel": "reels", "demo": "demos", "meeting": "meetings", "talk": "talks",
    "tutorial": "tutorials", "personal": "personal", "interview": "interviews", "instruction": "instructions",
}


def build_remote_path(date: str, video_type: str, filename: str, remote_base: str = "Videos") -> str:
    year = date[:4]
    type_dir = TYPE_PLURAL.get(video_type, video_type)
    return f"{remote_base}/{year}/{type_dir}/{filename}"


def build_rsync_command(local_path: str, remote_path: str, ssh_host: str, dry_run: bool = False) -> list[str]:
    cmd = ["rsync", "-avz", "--progress"]
    if dry_run:
        cmd.append("--dry-run")
    cmd.append(local_path)
    remote_dir = "/".join(remote_path.split("/")[:-1])
    cmd.append(f"{ssh_host}:{remote_dir}/")
    return cmd


def sync_video(local_path: str, remote_path: str, ssh_host: str, dry_run: bool = False) -> dict:
    remote_dir = "/".join(remote_path.split("/")[:-1])
    subprocess.run(["ssh", ssh_host, f"mkdir -p {shlex.quote(remote_dir)}"], capture_output=True, timeout=15)
    cmd = build_rsync_command(local_path, remote_path, ssh_host, dry_run=dry_run)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode == 0:
            return {"success": True, "remote_path": remote_path}
        return {"success": False, "error": result.stderr.strip()}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "rsync timed out after 10 minutes"}
