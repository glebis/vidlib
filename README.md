# vidlib

Agent-first CLI for cataloguing, transcribing, and visually analyzing personal video files.

vidlib turns a scattered collection of video files into a searchable, organized library with full-text search across transcripts, OCR text, and AI-generated descriptions.

## What it does

- **Catalogue** videos with consistent naming (`YYYYMMDD-type-slug.ext`) and metadata
- **Transcribe** audio using local MLX Whisper or cloud Groq API
- **Analyze** video frames using Apple Vision (OCR, face detection) and VLMs (Ollama, Gemini)
- **Search** across descriptions, transcripts, OCR text, tags, and people via FTS5
- **Sync** to remote storage via rsync/SSH
- **Export** in JSON (Schema.org VideoObject compatible) or CSV

All commands output JSON by default, making vidlib easy to integrate with AI agents, scripts, and automation pipelines.

## Quick start

```bash
pip install vidlib

# Catalogue a video
vidlib add video.mp4 --type demo --slug product-walkthrough

# Scan a folder
vidlib batch ~/Downloads --no-llm

# Search your library
vidlib search "machine learning"

# Transcribe (requires MLX Whisper or Groq API key)
vidlib transcribe 1 --backend mlx

# Visual analysis (requires Ollama with qwen2.5vl:3b)
vidlib analyze 1 --backend ollama
```

## Installation

### From source

```bash
git clone https://github.com/glebis/vidlib.git
cd vidlib
pip install -e .
```

### With transcription support

```bash
# Local transcription (Apple Silicon)
pip install -e ".[mlx]"

# Apple Vision OCR/face detection (macOS only)
pip install -e ".[apple]"

# All optional dependencies
pip install -e ".[mlx,apple,dev]"
```

### Requirements

- Python 3.11+
- ffmpeg / ffprobe (`brew install ffmpeg`)
- For transcription: MLX Whisper (local) or Groq API key (cloud)
- For vision: Ollama with `qwen2.5vl:3b` (local) or Gemini API key (cloud)

## Commands

| Command | Description |
|---------|-------------|
| `vidlib scan <path>` | Probe files, suggest names |
| `vidlib add <path>` | Catalogue a video |
| `vidlib search <query>` | Full-text search |
| `vidlib info <id>` | Show full record |
| `vidlib edit <id>` | Update metadata |
| `vidlib stats` | Library statistics |
| `vidlib batch <folder>` | Scan folder for batch processing |
| `vidlib sync --all` | Sync to remote storage |
| `vidlib export` | Export catalogue as JSON or CSV |
| `vidlib transcribe <id>` | Transcribe audio |
| `vidlib analyze <id>` | Visual analysis |
| `vidlib config --show` | Show configuration |
| `vidlib models list` | Show backend status |
| `vidlib models install <backend>` | Install a model |

Use `--human` before any command for human-readable output instead of JSON.

## Video types

`reel` `demo` `meeting` `talk` `tutorial` `personal` `interview` `instruction`

## Architecture

```
~/.vidlib/
  catalogue.db     # SQLite with FTS5 full-text search
  config.toml      # Backend and sync configuration
```

### Transcription backends

| Backend | Type | Model | Setup |
|---------|------|-------|-------|
| MLX Whisper | Local | whisper-large-v3-turbo | `pip install mlx-whisper` |
| Groq | Cloud | whisper-large-v3-turbo | Set `GROQ_API_KEY` |

### Vision backends

| Backend | Type | Model | Setup |
|---------|------|-------|-------|
| Apple Vision | Local | macOS built-in | `pip install pyobjc-framework-Vision` |
| Ollama | Local | qwen2.5vl:3b | `ollama pull qwen2.5vl:3b` |
| Gemini Flash | Cloud | gemini-2.5-flash | Set `GEMINI_API_KEY` |

## Configuration

```bash
vidlib config --show                              # View config
vidlib config --set transcribe.default_backend=groq
vidlib config --set sync.enabled=true
vidlib config --set sync.ssh_host=my-nas
vidlib config --set sync.remote_base=Videos
```

## Export format

vidlib exports follow [Schema.org VideoObject](https://schema.org/VideoObject) conventions:

```json
{
  "@type": "VideoObject",
  "name": "20260510-demo-product-walkthrough.mp4",
  "description": "A walkthrough of the new dashboard features",
  "duration": "PT155S",
  "dateCreated": "2026-05-10",
  "encodingFormat": "video/mp4",
  "width": 1920,
  "height": 1080,
  "transcript": "Today we'll walk through...",
  "vidlib:type": "demo",
  "vidlib:tags": ["product", "dashboard"],
  "vidlib:visionAnalysis": {
    "summary": "Screen recording of a web dashboard",
    "videoType": "screen-recording",
    "ocrText": "Dashboard - Analytics - Settings"
  }
}
```

## Development

```bash
git clone https://github.com/glebis/vidlib.git
cd vidlib
pip install -e ".[dev]"
pytest -v
```

154 tests covering database, naming, probing, hashing, transcription, vision, and CLI.

## Background

vidlib was built during the [Claude Code Lab](https://claude.salient.community/) -- a hands-on program for building AI-powered tools with Claude Code.

## Contributing

Contributions welcome! Please:

- Open an issue or discussion before large changes
- Include tests for new features
- Follow existing code patterns

See [Discussions](https://github.com/glebis/vidlib/discussions) for questions and ideas.

## License

[MIT](LICENSE)

---

If you find vidlib useful, please star the repo on GitHub.
