"""
Subtitles & Caption Generator for yt-clipper:
- Slices full video transcripts into clip-relative .srt subtitles.
- Converts timestamps to standard SubRip (HH:MM:SS,mmm) format.
- Prepares subtitle streams for external use or FFmpeg burn-in.
"""

import os
from typing import List, Dict, Any, Optional


def format_srt_timestamp(seconds: float) -> str:
    """Convert seconds into SubRip timestamp format: HH:MM:SS,mmm."""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hrs = total_ms // 3600000
    mins = (total_ms % 3600000) // 60000
    secs = (total_ms % 60000) // 1000
    ms = total_ms % 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def extract_clip_subtitles(
    transcript: List[Dict[str, Any]],
    clip_start_sec: float,
    clip_end_sec: float
) -> List[Dict[str, Any]]:
    """
    Extract transcript snippets falling within [clip_start_sec, clip_end_sec]
    and rebase their timestamps relative to the clip start (00:00:00).
    """
    clip_subs = []
    clip_duration = clip_end_sec - clip_start_sec

    for item in transcript:
        item_start = item.get("start", 0.0)
        item_end = item.get("end", item_start)
        text = item.get("text", "").strip()

        # Check if the snippet overlaps with the clip window
        if item_end <= clip_start_sec or item_start >= clip_end_sec:
            continue

        rel_start = max(0.0, item_start - clip_start_sec)
        rel_end = min(clip_duration, item_end - clip_start_sec)

        if rel_end <= rel_start or not text:
            continue

        clip_subs.append({
            "start": round(rel_start, 3),
            "end": round(rel_end, 3),
            "text": text,
        })

    return clip_subs


def write_srt_file(subtitles: List[Dict[str, Any]], output_path: str) -> bool:
    """Write subtitle entries into a standard .srt file."""
    if not subtitles:
        return False

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    lines = []
    for idx, sub in enumerate(subtitles, 1):
        start_str = format_srt_timestamp(sub["start"])
        end_str = format_srt_timestamp(sub["end"])
        lines.append(str(idx))
        lines.append(f"{start_str} --> {end_str}")
        lines.append(sub["text"])
        lines.append("")  # Blank line separator

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return True
    except Exception as e:
        print(f"  [Warning] Failed to write SRT file {output_path}: {e}")
        return False


def generate_clip_srt(
    transcript: List[Dict[str, Any]],
    clip_start_sec: float,
    clip_end_sec: float,
    output_srt_path: str
) -> Optional[str]:
    """Generate and write a clip-relative .srt file. Returns path on success."""
    subs = extract_clip_subtitles(transcript, clip_start_sec, clip_end_sec)
    if write_srt_file(subs, output_srt_path):
        return os.path.abspath(output_srt_path)
    return None
