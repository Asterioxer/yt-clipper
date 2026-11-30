# 🎬 yt-clipper

[![PyPI version](https://img.shields.io/pypi/v/yt-clipper.svg)](https://pypi.org/project/yt-clipper/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-orange.svg)](https://ollama.com)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Fast_Slicing-green.svg)](https://ffmpeg.org)

> **100% Free, Local AI YouTube Video Highlight Finder & Shorts/TikTok Maker**  
> *Zero subscriptions • Zero paid API keys • Auto-managed local models via Ollama & FFmpeg*

**yt-clipper** turns long YouTube videos, podcasts, and livestreams into viral short-form clips (**YouTube Shorts, TikTok, Instagram Reels**) using **local AI models** running directly on your computer.

---

## ⚡ Flagship Features

- **📱 Vertical 9:16 Shorts & Reels Transformation:**
  Convert standard 16:9 widescreen videos into vertical 9:16 videos with professional blurred background padding (OpusClip/Klap style) or smart center crop.
- **💬 Synchronized Subtitles (.srt & Burn-in):**
  Automatically slices timed captions into clip-relative `.srt` files alongside each MP4. Optionally burn stylized captions directly onto the video.
- **🤖 100% Local AI Analysis:**
  Evaluates hooks, retention, punchlines, debate climaxes, and categories (`Humor`, `Reaction`, `Story`, `Insight`, `Action`) via local Ollama models.
- **⚡ Instant Local Caching:**
  Caches transcript ingestion and LLM results so you can re-run with different scores, formats, or interactive choices in 1 second without waiting.
- **🎯 Interactive Clip Selection (`--select` / `-i`):**
  Review the highlight score table first, then choose exactly which moments to download and slice (e.g. `1, 3, 5-8` or `all`).
- **🚀 Zero Configuration:**
  If you don't have an AI model yet, `yt-clipper` auto-starts Ollama and pulls a high-quality model (like `llama3.2:3b`) with live progress bars.

---

## 📦 Installation

### Recommended: Install via pip
```bash
pip install yt-clipper
```

### From GitHub
```bash
pip install git+https://github.com/Asterioxer/yt-clipper.git
```

### Prerequisites
1. **[Ollama](https://ollama.com):** Free local AI runner for macOS, Windows, and Linux.
2. **[FFmpeg](https://ffmpeg.org):** Ensure `ffmpeg` is available on your system PATH.

---

## 🚀 Quick Usage

Once installed, run `clipper` or `yt-clipper` from any terminal:

### 1. Scan Highlights in Seconds (No Video Download)
Quickly preview the best moments and viral scores from a 2-hour podcast:
```bash
clipper --url "https://youtu.be/VIDEO_ID" --no-cut
```

### 2. Create 9:16 Vertical Shorts for TikTok & Reels
Automatically converts widescreen video into vertical format with blurred background padding:
```bash
clipper --url "https://youtu.be/VIDEO_ID" --vertical --min-score 8
```

### 3. Burn Stylized Subtitles onto Vertical Clips
Burns dynamic captions directly onto each short-form video:
```bash
clipper --url "https://youtu.be/VIDEO_ID" --vertical --burn-subs
```

### 4. Interactive Mode: Pick Exact Clips to Cut
Inspect the highlight table in your terminal and select only the clips you want:
```bash
clipper --url "https://youtu.be/VIDEO_ID" --select
```

### 5. Use a Custom Local Model
```bash
clipper --url "https://youtu.be/VIDEO_ID" --model "qwen3.5:4b"
```

---

## ⚙️ Options & Arguments

| Flag | Shorthand | Default | Description |
| :--- | :---: | :---: | :--- |
| `--url` | `-u` | *(Prompt)* | YouTube URL or 11-char Video ID |
| `--min-score` | `-s` | `7` | Minimum highlight quality score (1–10) |
| `--vertical` | `-916` | `False` | Convert clips to 9:16 vertical video for Shorts & TikTok |
| `--aspect` | | `original` | Aspect ratio: `original`, `vertical`, `9:16`, `square`, `1:1` |
| `--layout` | | `blur` | Vertical layout style: `blur` (blurred background) or `crop` (center crop) |
| `--burn-subs` | | `False` | Burn stylized captions directly into video clips |
| `--select` | `-i` | `False` | Interactive mode to pick specific clip numbers to cut |
| `--model` | `-m` | Auto | Ollama model name (auto-detected or auto-pulled) |
| `--no-cut` | | `False` | Extract timestamps and reports only; skip video download |
| `--fast-cut` | | `False` | Instant stream copy (`-c copy`) without re-encoding (landscape only) |
| `--quality` | `-q` | `1080` | Max video resolution height (e.g. 720, 1080) |
| `--chunk-size` | | `240` | Transcript context window size in seconds |
| `--max-chunks` | | None | Limit transcript chunks to analyze (useful for long 3h+ videos) |
| `--no-cache` | | `False` | Bypass cache and force fresh transcript & AI analysis |
| `--output-dir` | `-o` | `clips` | Directory to save clips and summaries |

---

## 📂 Output Folder Structure

When processing with clipping enabled:
```
clips/
├── highlights_summary.json           # Structured JSON metadata & categories
├── highlights_summary.md             # Markdown table of timestamps, hooks & scores
├── source/
│   └── [video_id].mp4                # Downloaded source video
└── clips/
    ├── clip_01_[00-10-00_to_00-11-14]_The_Great_Escape_vertical.mp4
    ├── clip_01_[00-10-00_to_00-11-14]_The_Great_Escape.srt
    ├── clip_02_[00-21-24_to_00-23-58]_Daring_Escape_vertical.mp4
    ├── clip_02_[00-21-24_to_00-23-58]_Daring_Escape.srt
    └── ...
```

---

## 📄 License
MIT License. Free for personal, open-source, and commercial use.
