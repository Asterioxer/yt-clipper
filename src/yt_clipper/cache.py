"""
Cache Manager for yt-clipper:
- Caches video metadata, parsed transcripts, and LLM highlight predictions.
- Enables instant re-runs (e.g. changing aspect ratio, cutting different scores, or inspecting).
"""

import os
import json
from typing import Dict, Any, Optional, List


DEFAULT_CACHE_DIR = ".yt_clipper_cache"


def get_cache_path(video_id: str, cache_dir: str = DEFAULT_CACHE_DIR) -> str:
    """Return path to cache JSON file for a given video ID."""
    return os.path.join(cache_dir, f"{video_id}.json")


def load_cached_session(
    video_id: str,
    cache_dir: str = DEFAULT_CACHE_DIR
) -> Optional[Dict[str, Any]]:
    """Load cached session data if available."""
    cache_file = get_cache_path(video_id, cache_dir)
    if not os.path.exists(cache_file):
        return None

    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "metadata" in data and "transcript" in data and "highlights" in data:
                return data
    except Exception:
        pass
    return None


def save_cached_session(
    video_id: str,
    metadata: Dict[str, Any],
    transcript: List[Dict[str, Any]],
    highlights: List[Dict[str, Any]],
    cache_dir: str = DEFAULT_CACHE_DIR
) -> str:
    """Save session data for instant reuse."""
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = get_cache_path(video_id, cache_dir)
    data = {
        "video_id": video_id,
        "metadata": metadata,
        "transcript": transcript,
        "highlights": highlights,
    }
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"  [Warning] Failed to write cache: {e}")
    return cache_file
