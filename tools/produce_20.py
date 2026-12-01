"""Produce 20 viral Shorts alternating turn-by-turn (Hindi <-> English)
and schedule them on YouTube at 12:00 PM and 6:00 PM IST server-side.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console

from factory import db, notify
from factory.config import cfg, ROOT
from factory.agents import finder, editor, finishing_editor, uploader, trend_scout
from factory.utils import media

console = Console()
TARGET_COUNT = 20
CLIPS_PER_SOURCE = 2


def is_hindi_source(channel: str, url: str) -> bool:
    c = f"{channel} {url}".lower()
    return any(k in c for k in ["ranveer", "rajshamani", "beerbiceps", "figuringout", "allahbadia", "hindi"])


def get_pipeline_counts() -> tuple[int, int, int]:
    """Returns (scheduled_slots_on_yt, ready_in_queue, uploaded_live)."""
    with db.conn() as c:
        edited_clips = len(c.execute("SELECT id FROM clips WHERE status='edited'").fetchall())
        uploaded_clips = len(c.execute("SELECT id FROM clips WHERE status='uploaded'").fetchall())
    taken_yt = len(uploader._taken_slots())
    return taken_yt, edited_clips, uploaded_clips


def auto_approve_top(n: int) -> int:
    """Approve top N candidates, reject remaining to keep queue clean."""
    cands = db.clips_by_status("candidate")
    approved = 0
    for c in cands:
        if approved < n:
            db.set_clip_status(c["id"], "approved")
            approved += 1
        else:
            db.set_clip_status(c["id"], "rejected")
    return approved


def main():
    console.rule("[bold cyan]PRODUCE 20 SHORTS: TURN-BY-TURN SCHEDULER[/]")
    
    hindi_sources = cfg.get("scheduler.sources_hindi", [
        "https://www.youtube.com/@RanveerAllahbadia/videos",
        "https://www.youtube.com/@rajshamani/videos"
    ])
    english_sources = cfg.get("scheduler.sources_english", [
        "https://www.youtube.com/@joerogan/videos",
        "https://www.youtube.com/@TheDiaryOfACEO/videos"
    ])

    processed = set(db.processed_urls())
    console.print(f"[dim]Already processed URLs in DB: {len(processed)}[/]")

    # Check already available candidates/edited clips
    existing_edited = db.clips_by_status("edited")
    existing_cands = db.clips_by_status("candidate")

    if existing_cands and not existing_edited:
        console.print(f"[yellow]Approving top {CLIPS_PER_SOURCE} from existing candidates...[/]")
        auto_approve_top(CLIPS_PER_SOURCE)
        editor.edit_all()
        finishing_editor.finish_all()
        finishing_editor.ensure_floor()

    # Determine starting language turn
    last_lang = "hindi"
    with db.conn() as c:
        row = c.execute("SELECT url, channel FROM sources ORDER BY id DESC LIMIT 1").fetchone()
        if row:
            ch, u = row["channel"] or "", row["url"] or ""
            last_lang = "hindi" if is_hindi_source(ch, u) else "english"

    next_lang = "english" if last_lang == "hindi" else "hindi"

    iteration = 0
    max_iterations = 15

    while iteration < max_iterations:
        with db.conn() as c:
            total_produced = len(c.execute("SELECT id FROM clips WHERE status IN ('edited', 'uploaded')").fetchall())

        console.print(f"\n[bold yellow]Progress: {total_produced} / {TARGET_COUNT} clips produced.[/]")
        if total_produced >= TARGET_COUNT:
            console.print("[bold green]✓ Reached target of 20 clips![/]")
            break

        iteration += 1
        target_lang = next_lang
        console.rule(f"[bold magenta]Step {iteration}: Finding {target_lang.upper()} Source[/]")
        
        sources_pool = hindi_sources if target_lang == "hindi" else english_sources
        url = media.pick_next(sources_pool, skip_urls=db.processed_urls())
        
        if not url:
            console.print(f"[yellow]No new {target_lang} source found, checking other pool...[/]")
            other_pool = english_sources if target_lang == "hindi" else hindi_sources
            url = media.pick_next(other_pool, skip_urls=db.processed_urls())
            if not url:
                console.print("[red]No fresh downloadable videos found across any sources.[/]")
                break
            target_lang = "english" if target_lang == "hindi" else "hindi"

        console.print(f"[green]Selected Source ({target_lang}):[/] {url}")
        try:
            n = finder.find(url)
            if n > 0:
                auto_approve_top(CLIPS_PER_SOURCE)
                editor.edit_all()
                finishing_editor.finish_all()
                finishing_editor.ensure_floor()
                # Schedule any ready clips immediately
                try:
                    uploader.schedule_day(assume_yes=True)
                except Exception as ex_sched:
                    console.print(f"[yellow]Scheduling note: {ex_sched}[/]")
        except Exception as ex:
            console.print(f"[red]Error on source {url}: {ex}[/]")

        # Toggle turn for next iteration
        next_lang = "english" if target_lang == "hindi" else "hindi"

    # Schedule everything on YouTube
    console.rule("[bold green]Scheduling Clips on YouTube[/]")
    try:
        uploader.schedule_day(assume_yes=True)
    except Exception as ex:
        console.print(f"[red]Scheduling batch error: {ex}[/]")

    # Final Summary
    with db.conn() as c:
        edited_count = len(c.execute("SELECT id FROM clips WHERE status='edited'").fetchall())
        uploaded_count = len(c.execute("SELECT id FROM clips WHERE status='uploaded'").fetchall())

    taken_slots = len(uploader._taken_slots())
    console.rule("[bold cyan]PRODUCTION SUMMARY[/]")
    console.print(f"Total Produced: {edited_count + uploaded_count} / {TARGET_COUNT}")
    console.print(f"Scheduled/Live on YouTube: {uploaded_count} (active scheduled slots: {taken_slots})")
    console.print(f"Ready in Queue: {edited_count}")


if __name__ == "__main__":
    main()
