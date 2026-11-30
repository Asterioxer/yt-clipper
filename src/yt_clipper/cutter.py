"""
FFmpeg Video Slicer:
- Losslessly or frame-accurately extracts highlight clips using FFmpeg.
- Aspect ratio conversion: Landscape (16:9), Vertical Shorts/Reels/TikTok (9:16), and Square (1:1).
- Vertical layouts: Blurred background overlay (OpusClip/Klap style) or Smart Center Crop.
- Subtitle export: Automatic clip-relative .srt files alongside each MP4.
- Subtitle burn-in: Burns subtitles directly into video with professional font styling.
"""

import os
import re
import subprocess
from typing import List, Dict, Any, Optional
from .ingest import parse_timestamp
from .subtitles import generate_clip_srt


def sanitize_filename(name: str) -> str:
    """Sanitize title into a safe file name."""
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    name = re.sub(r"\s+", "_", name.strip())
    return name[:60]


def escape_ffmpeg_path(path: str) -> str:
    """Escape Windows file paths for FFmpeg filter arguments."""
    abs_path = os.path.abspath(path).replace("\\", "/")
    # Escape colon for Windows drive letters like C\:
    return abs_path.replace(":", "\\:")


def cut_clip(
    source_video_path: str,
    start_time: str,
    end_time: str,
    output_path: str,
    accurate: bool = True,
    aspect_ratio: str = "original",
    vertical_mode: str = "blur",
    srt_path: Optional[str] = None,
    burn_subtitles: bool = False
) -> bool:
    """
    Cut a video clip from source_video_path between start_time and end_time.
    Supports aspect ratio transformations (vertical 9:16, square 1:1) and burned-in subtitles.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    aspect_ratio = aspect_ratio.lower().strip()
    is_vertical = aspect_ratio in ("vertical", "9:16", "shorts", "reels", "tiktok")
    is_square = aspect_ratio in ("square", "1:1")

    # Fast stream copy can only be used for original aspect ratio without subtitle burn-in
    if not accurate and not is_vertical and not is_square and not burn_subtitles:
        cmd = [
            "ffmpeg", "-y",
            "-ss", start_time,
            "-to", end_time,
            "-i", source_video_path,
            "-c", "copy",
            output_path
        ]
    else:
        # Re-encoding path with filters
        esc_srt = escape_ffmpeg_path(srt_path) if (burn_subtitles and srt_path and os.path.exists(srt_path)) else None

        if is_vertical:
            if vertical_mode == "crop":
                vf = "crop=ih*9/16:ih:(in_w-out_w)/2:0,scale=1080:1920"
                if esc_srt:
                    vf += f",subtitles={esc_srt}:force_style='FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=70'"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-vf", vf,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]
            else:
                # Blurred background overlay
                fc = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:25[bg];[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
                if esc_srt:
                    fc += f",subtitles={esc_srt}:force_style='FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=70'"
                fc += "[outv]"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-filter_complex", fc,
                    "-map", "[outv]",
                    "-map", "0:a?",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]
        elif is_square:
            if vertical_mode == "crop":
                vf = "crop=ih:ih:(in_w-out_w)/2:0,scale=1080:1080"
                if esc_srt:
                    vf += f",subtitles={esc_srt}:force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=45'"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-vf", vf,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]
            else:
                fc = "[0:v]scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080,boxblur=25:25[bg];[0:v]scale=1080:1080:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
                if esc_srt:
                    fc += f",subtitles={esc_srt}:force_style='FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=45'"
                fc += "[outv]"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-filter_complex", fc,
                    "-map", "[outv]",
                    "-map", "0:a?",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]
        else:
            # Original aspect ratio (16:9)
            if esc_srt:
                vf = f"subtitles={esc_srt}:force_style='FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=30'"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-vf", vf,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]
            else:
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", start_time,
                    "-to", end_time,
                    "-i", source_video_path,
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "128k",
                    output_path
                ]

    try:
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except subprocess.CalledProcessError as e:
        err_msg = e.stderr.decode("utf-8", errors="ignore")[:400]
        print(f"  [Error cutting clip {output_path}]: {err_msg}")
        return False


def cut_all_highlights(
    source_video_path: str,
    highlights: List[Dict[str, Any]],
    output_dir: str = "clips",
    transcript: Optional[List[Dict[str, Any]]] = None,
    accurate: bool = True,
    aspect_ratio: str = "original",
    vertical_mode: str = "blur",
    burn_subtitles: bool = False
) -> List[Dict[str, Any]]:
    """
    Cut all highlight segments into MP4 files, generate .srt files, and record summary metadata.
    """
    os.makedirs(output_dir, exist_ok=True)
    results = []

    for idx, h in enumerate(highlights, 1):
        safe_title = sanitize_filename(h["title"])
        start_clean = h["start_time"].replace(":", "-")
        end_clean = h["end_time"].replace(":", "-")
        aspect_suffix = "_vertical" if aspect_ratio in ("vertical", "9:16", "shorts", "reels", "tiktok") else ("_square" if aspect_ratio in ("square", "1:1") else "")
        filename = f"clip_{idx:02d}_[{start_clean}_to_{end_clean}]_{safe_title}{aspect_suffix}.mp4"
        out_path = os.path.join(output_dir, filename)

        # 1. Generate clip-relative .srt file if transcript is available
        srt_path = None
        if transcript:
            try:
                start_sec = parse_timestamp(h["start_time"])
                end_sec = parse_timestamp(h["end_time"])
                srt_filename = f"clip_{idx:02d}_[{start_clean}_to_{end_clean}]_{safe_title}.srt"
                srt_out = os.path.join(output_dir, srt_filename)
                srt_path = generate_clip_srt(transcript, start_sec, end_sec, srt_out)
            except Exception as e:
                print(f"  [Warning] SRT generation failed for clip {idx}: {e}")

        # 2. Cut video with FFmpeg
        success = cut_clip(
            source_video_path=source_video_path,
            start_time=h["start_time"],
            end_time=h["end_time"],
            output_path=out_path,
            accurate=accurate,
            aspect_ratio=aspect_ratio,
            vertical_mode=vertical_mode,
            srt_path=srt_path,
            burn_subtitles=burn_subtitles
        )

        if success:
            file_size_mb = round(os.path.getsize(out_path) / (1024 * 1024), 2)
            results.append({
                **h,
                "clip_number": idx,
                "filename": filename,
                "file_path": os.path.abspath(out_path),
                "srt_path": srt_path,
                "file_size_mb": file_size_mb,
                "aspect_ratio": aspect_ratio,
                "burned_subtitles": burn_subtitles,
            })

    return results
