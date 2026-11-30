#!/usr/bin/env python3
"""
CLI entry point for yt-clipper.
Can be executed directly or via the console script entry points (`clipper` / `yt-clipper`).
"""

import os
import sys
import json
import argparse
from typing import List, Set
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from .ingest import (
    extract_video_id,
    get_video_metadata,
    fetch_transcript,
    download_source_video,
)
from .analyzer import (
    chunk_transcript,
    analyze_chunk_with_llm,
    deduplicate_and_rank_highlights,
)
from .cutter import cut_all_highlights
from .ollama_manager import prepare_model
from .cache import load_cached_session, save_cached_session

console = Console()


def parse_selection(selection_str: str, max_count: int) -> List[int]:
    """
    Parse a user selection string like '1, 3, 5-8' or 'all' into 1-based indices.
    """
    selection_str = selection_str.strip().lower()
    if selection_str in ("all", "*", ""):
        return list(range(1, max_count + 1))
    if selection_str in ("none", "q", "quit", "exit"):
        return []

    indices: Set[int] = set()
    parts = [p.strip() for p in selection_str.split(",") if p.strip()]

    for part in parts:
        if "-" in part:
            sub = part.split("-")
            if len(sub) == 2 and sub[0].isdigit() and sub[1].isdigit():
                start, end = int(sub[0]), int(sub[1])
                for num in range(start, end + 1):
                    if 1 <= num <= max_count:
                        indices.add(num)
        elif part.isdigit():
            num = int(part)
            if 1 <= num <= max_count:
                indices.add(num)

    return sorted(list(indices))


def save_markdown_report(metadata: dict, highlights: list, output_path: str):
    """Save a clean Markdown summary for editors."""
    lines = [
        f"# Highlight Report: {metadata.get('title', 'Video Highlights')}",
        f"- **Channel:** {metadata.get('uploader', 'N/A')}",
        f"- **Source URL:** {metadata.get('url', 'N/A')}",
        f"- **Total Duration:** {metadata.get('duration_str', 'N/A')}",
        f"- **Highlights Found:** {len(highlights)}",
        "",
        "---",
        "",
        "| # | Timestamps | Duration | Score | Category | Title | Hook / Opening | Reason |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for idx, h in enumerate(highlights, 1):
        ts = f"`{h['start_time']} - {h['end_time']}`"
        dur = f"{int(h['duration_sec'])}s"
        score = f"⭐ **{h['score']}/10**"
        category = h.get("category", "Moment")
        title = h['title'].replace("|", "-")
        hook = h.get('hook', '').replace("|", "-")
        reason = h.get('reason', '').replace("|", "-")
        lines.append(f"| {idx} | {ts} | {dur} | {score} | {category} | {title} | {hook} | {reason} |")

    lines.append("")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(
        prog="clipper",
        description="Extract the best highlights and viral moments from YouTube videos using Local LLMs (Ollama) & FFmpeg.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # 1. Quick scan for highlights without downloading video:
  clipper --url "https://youtu.be/VIDEO_ID" --no-cut

  # 2. Cut vertical 9:16 Shorts/Reels/TikTok clips with subtitles:
  clipper --url "https://youtu.be/VIDEO_ID" --vertical --min-score 8

  # 3. Interactive mode: choose exact clips to cut:
  clipper --url "https://youtu.be/VIDEO_ID" --select

  # 4. Burn stylized subtitles directly onto vertical clips:
  clipper --url "https://youtu.be/VIDEO_ID" --vertical --burn-subs
        """
    )
    # Core Ingestion & LLM flags
    parser.add_argument("--url", "-u", type=str, help="YouTube video URL or Video ID")
    parser.add_argument("--min-score", "-s", type=int, default=7, help="Minimum highlight score (1-10, default: 7)")
    parser.add_argument("--model", "-m", type=str, default=None, help="Local Ollama model name (default: auto-detected or auto-downloaded)")
    parser.add_argument("--output-dir", "-o", type=str, default="clips", help="Output directory (default: 'clips')")
    parser.add_argument("--quality", "-q", type=int, default=1080, help="Max video height in pixels for download (default: 1080)")
    parser.add_argument("--chunk-size", type=int, default=240, help="Transcript chunk size in seconds (default: 240)")
    parser.add_argument("--max-chunks", type=int, default=None, help="Limit number of chunks to analyze (useful for long 2h+ videos)")

    # Slicing & Cutting Options
    parser.add_argument("--no-cut", action="store_true", help="Only identify timestamps and generate reports; do not download or cut video")
    parser.add_argument("--fast-cut", action="store_true", help="Use instant stream copy (-c copy) instead of frame-accurate re-encode (original aspect only)")
    parser.add_argument("--aspect", type=str, choices=["original", "vertical", "9:16", "square", "1:1"], default="original", help="Output aspect ratio (default: 'original')")
    parser.add_argument("--vertical", "-916", action="store_true", help="Shortcut for 9:16 vertical video (YouTube Shorts, TikTok, Instagram Reels)")
    parser.add_argument("--layout", type=str, choices=["blur", "crop"], default="blur", help="Vertical layout mode: 'blur' (blurred background overlay) or 'crop' (center crop)")

    # Subtitles & Interactive Selection
    parser.add_argument("--burn-subs", "--burn-subtitles", dest="burn_subs", action="store_true", help="Burn stylized captions directly onto the video clips")
    parser.add_argument("--select", "-i", action="store_true", help="Interactive selection mode: choose which clips to cut after previewing table")
    parser.add_argument("--no-cache", action="store_true", help="Bypass local cache and force fresh transcript ingestion and LLM analysis")
    parser.add_argument("--cache-dir", type=str, default=".yt_clipper_cache", help="Directory for caching video transcripts and highlights")

    args = parser.parse_args()

    # Normalize vertical flag
    aspect_ratio = "vertical" if args.vertical else args.aspect

    console.print(Panel.fit(
        "[bold cyan]🎬 Local AI YouTube Clipper & Shorts Maker[/bold cyan]\n"
        "[dim]100% Free • Zero Subscriptions • Auto-Managed Local LLM (Ollama) & FFmpeg[/dim]",
        border_style="cyan"
    ))

    # 1. Prompt for URL if not provided via CLI
    video_input = args.url
    if not video_input:
        video_input = console.input("\n[bold yellow]Enter YouTube URL or Video ID:[/bold yellow] ").strip()
        if not video_input:
            console.print("[red]No URL provided. Exiting.[/red]")
            sys.exit(1)

    try:
        video_id = extract_video_id(video_input)
    except Exception as e:
        console.print(f"[red]Error parsing URL: {e}[/red]")
        sys.exit(1)

    # 2. Check Cache
    cached_session = None
    if not args.no_cache:
        cached_session = load_cached_session(video_id, cache_dir=args.cache_dir)

    if cached_session:
        console.print(f"\n[green]⚡ Using cached transcript and highlight analysis for [[bold cyan]{video_id}[/bold cyan]][/green]")
        metadata = cached_session["metadata"]
        transcript = cached_session["transcript"]
        all_raw_highlights = cached_session["highlights"]
        chosen_model = "cached"
    else:
        # 3. Check and prepare Ollama model (auto-pulls if needed!)
        chosen_model = prepare_model(args.model)
        console.print(f"[green]✓[/green] Active Local LLM: [bold magenta]{chosen_model}[/bold magenta]")

        # 4. Ingest Video Metadata & Subtitles
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
            console=console
        ) as progress:
            task1 = progress.add_task("[cyan]Fetching video metadata...", total=None)
            try:
                metadata = get_video_metadata(video_input)
                progress.update(task1, completed=True)
            except Exception as e:
                console.print(f"[red]Failed to fetch video metadata: {e}[/red]")
                sys.exit(1)

            task2 = progress.add_task("[cyan]Fetching timestamped transcript...", total=None)
            try:
                transcript = fetch_transcript(video_input)
                progress.update(task2, completed=True)
            except Exception as e:
                console.print(f"[red]Transcript error: {e}[/red]")
                sys.exit(1)

        console.print(f"\n[bold]Title:[/bold] {metadata['title']}")
        console.print(f"[bold]Channel:[/bold] {metadata['uploader']} | [bold]Duration:[/bold] {metadata['duration_str']}")
        console.print(f"[bold]Transcript:[/bold] {len(transcript)} timed snippets loaded successfully.\n")

        # 5. Semantic Chunking
        chunks = chunk_transcript(transcript, chunk_duration_sec=args.chunk_size, overlap_sec=40)
        if args.max_chunks and len(chunks) > args.max_chunks:
            console.print(f"[yellow]Limiting analysis to first {args.max_chunks} of {len(chunks)} chunks (--max-chunks).[/yellow]")
            chunks = chunks[:args.max_chunks]
        else:
            console.print(f"[cyan]Analyzing content across {len(chunks)} contextual chunk(s)...[/cyan]")

        # 6. Analyze with Local LLM
        all_raw_highlights = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            llm_task = progress.add_task(f"[magenta]Running {chosen_model} highlight analysis...", total=len(chunks))
            for idx, chunk in enumerate(chunks, 1):
                progress.update(llm_task, description=f"[magenta]Analyzing segment {idx}/{len(chunks)} ({chunk['start_str']} - {chunk['end_str']})...")
                found = analyze_chunk_with_llm(chunk, model=chosen_model)
                if found:
                    all_raw_highlights.extend(found)
                progress.advance(llm_task)

        # Save to Cache for instant re-runs
        save_cached_session(video_id, metadata, transcript, all_raw_highlights, cache_dir=args.cache_dir)

    # 7. Deduplicate and Rank
    highlights = deduplicate_and_rank_highlights(all_raw_highlights, min_score=args.min_score)

    if not highlights:
        console.print(f"\n[yellow]No highlights met the score threshold of {args.min_score}/10.[/yellow]")
        console.print("[dim]Tip: Try running again with `--min-score 5` or `--min-score 6`.[/dim]")
        sys.exit(0)

    # 8. Render Results Table
    aspect_label = "[bold magenta]9:16 Vertical (Shorts/Reels)[/bold magenta]" if aspect_ratio in ("vertical", "9:16") else "[cyan]Original (16:9)[/cyan]"
    table = Table(
        title=f"\n🌟 Top Highlights Identified ({len(highlights)}) • Format: {aspect_label}",
        border_style="green",
        header_style="bold green"
    )
    table.add_column("#", justify="center", style="cyan", width=3)
    table.add_column("Timestamps", justify="center", style="yellow", width=19)
    table.add_column("Length", justify="center", width=7)
    table.add_column("Score", justify="center", style="bold magenta", width=8)
    table.add_column("Category", justify="center", style="bold blue", width=10)
    table.add_column("Title & Reason", justify="left")

    for idx, h in enumerate(highlights, 1):
        ts = f"{h['start_time']} ➔ {h['end_time']}"
        dur = f"{int(h['duration_sec'])}s"
        score = f"{h['score']}/10"
        cat = h.get("category", "Moment")
        desc = f"[bold]{h['title']}[/bold]\n[dim]Hook: \"{h.get('hook', 'N/A')}\"[/dim]\n[italic dim]{h.get('reason', '')}[/italic dim]"
        table.add_row(str(idx), ts, dur, score, cat, desc)

    console.print(table)

    # 9. Save Metadata Reports
    os.makedirs(args.output_dir, exist_ok=True)
    summary_json = os.path.join(args.output_dir, "highlights_summary.json")
    summary_md = os.path.join(args.output_dir, "highlights_summary.md")

    with open(summary_json, "w", encoding="utf-8") as f:
        json.dump({"metadata": metadata, "highlights": highlights}, f, indent=2, ensure_ascii=False)
    save_markdown_report(metadata, highlights, summary_md)

    console.print(f"\n[green]✓[/green] Reports saved:")
    console.print(f"   • JSON: [bold]{summary_json}[/bold]")
    console.print(f"   • Markdown: [bold]{summary_md}[/bold]")

    # 10. Check if cutting is skipped
    if args.no_cut:
        console.print("\n[dim](Skipped video download and slicing due to --no-cut flag)[/dim]")
        return

    # 11. Interactive Selection if requested
    selected_highlights = highlights
    if args.select:
        console.print(f"\n[bold yellow]Interactive Selection Mode:[/bold yellow]")
        choice = console.input("Enter clip numbers to cut (e.g. [bold cyan]1, 3, 5-8[/bold cyan], or '[bold green]all[/bold green]'): ").strip()
        selected_indices = parse_selection(choice, len(highlights))
        if not selected_indices:
            console.print("[yellow]No clips selected. Exiting.[/yellow]")
            return
        selected_highlights = [highlights[i - 1] for i in selected_indices]
        console.print(f"[green]✓ Selected {len(selected_highlights)} clip(s) for rendering.[/green]")

    # 12. Download Source Video
    console.print("\n[bold cyan]Downloading source video to slice clips...[/bold cyan]")
    try:
        video_file = download_source_video(
            metadata["url"],
            output_dir=os.path.join(args.output_dir, "source"),
            max_height=args.quality
        )
        console.print(f"[green]✓[/green] Source video ready: [bold]{video_file}[/bold]")
    except Exception as e:
        console.print(f"[red]Failed to download source video: {e}[/red]")
        sys.exit(1)

    # 13. Slicing with FFmpeg
    console.print(f"\n[cyan]Slicing {len(selected_highlights)} clip(s) with FFmpeg ({aspect_label})...[/cyan]")
    accurate = not args.fast_cut
    sliced_clips = cut_all_highlights(
        source_video_path=video_file,
        highlights=selected_highlights,
        output_dir=os.path.join(args.output_dir, "clips"),
        transcript=transcript,
        accurate=accurate,
        aspect_ratio=aspect_ratio,
        vertical_mode=args.layout,
        burn_subtitles=args.burn_subs
    )

    console.print(f"\n[bold green]🎉 Done! {len(sliced_clips)} clip(s) extracted successfully into:[/bold green]")
    console.print(f"[bold cyan]{os.path.abspath(os.path.join(args.output_dir, 'clips'))}[/bold cyan]\n")
    for clip in sliced_clips:
        sub_info = f" [dim](+ {os.path.basename(clip['srt_path'])})[/dim]" if clip.get('srt_path') else ""
        burned_info = " 🔥 [bold red]Burned Subs[/bold red]" if clip.get("burned_subtitles") else ""
        console.print(f"  • [yellow]{clip['filename']}[/yellow] ({clip['file_size_mb']} MB) - Score: {clip['score']}/10{sub_info}{burned_info}")


if __name__ == "__main__":
    main()
