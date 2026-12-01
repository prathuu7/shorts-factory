"""Batch produce and schedule 10 clean, family-friendly videos (zero curse words, under-18 safe)
at 12:00 PM and 6:00 PM IST slots across upcoming dates.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console

from factory import db, notify
from factory.agents import finder, editor, finishing_editor, uploader
from factory.config import ROOT, cfg

console = Console()

TARGET_CLIPS = 10

# Curated episodes from Diary of a CEO and Joe Rogan known for high substance, mindset, science, and clean dialogue
SOURCES = [
    "https://www.youtube.com/watch?v=FRoQOzZRcpw",  # DOAC: Dr. David Perlmutter (Brain Health, Memory & Longevity)
    "https://www.youtube.com/watch?v=jv92XSW5NQE",  # JRE #2580: Kenneth Lacovara (Prehistoric Giants, Science & Discovery)
    "https://www.youtube.com/watch?v=dMBBOawFy_4",  # JRE #2578: Calley Means (Health, Food Industry & Fitness)
    "https://www.youtube.com/watch?v=FpIN6tYC5XM",  # DOAC: James Talarico (Mindset, Education & System Reform)
    "https://www.youtube.com/watch?v=9i5VBuUtTbg",  # JRE #2579: Gary Sinise (Service, Leadership & Humanity)
]


def run_batch():
    console.rule("[bold cyan]Step 1: Finding Clean Candidates (Zero Curse Words / Under 18)")

    # Count how many approved or edited clips we already have
    approved_count = len(db.clips_by_status("approved"))
    edited_count = len(db.clips_by_status("edited"))
    total_ready = approved_count + edited_count

    console.print(f"Current inventory: {approved_count} approved, {edited_count} edited. Target: {TARGET_CLIPS}")

    # Discover and approve candidates until we have TARGET_CLIPS
    for url in SOURCES:
        if total_ready >= TARGET_CLIPS:
            break

        console.print(f"\n[bold]Processing source:[/] {url}")
        try:
            n_found = finder.find(url)
            console.print(f"Found {n_found} clean candidate(s).")
        except Exception as ex:
            console.print(f"[yellow]Error finding clips for {url}: {ex}[/]")
            continue

        # Approve candidate clips from this source
        candidates = db.clips_by_status("candidate")
        needed = TARGET_CLIPS - total_ready
        to_approve = min(len(candidates), needed)

        for c in candidates[:to_approve]:
            db.set_clip_status(c["id"], "approved")
            total_ready += 1
            console.print(f"  [green]✓ Approved clip {c['id']}:[/] {c['title']}")

        # Reject any excess candidates from this episode to keep queue clean
        for c in candidates[to_approve:]:
            db.set_clip_status(c["id"], "rejected")

        console.print(f"Total ready for editing: {total_ready}/{TARGET_CLIPS}")

    if total_ready == 0:
        console.print("[red]No clean clips found across sources. Aborting.[/]")
        return

    console.rule(f"[bold cyan]Step 2: Rendering & Editing {total_ready} Vertical Shorts")
    editor.edit_all()

    console.rule("[bold cyan]Step 3: Finishing Editor Quality Review")
    finishing_editor.finish_all()
    finishing_editor.ensure_floor(min_queue=1)

    console.rule("[bold cyan]Step 4: Scheduling to YouTube (12:00 PM & 6:00 PM IST Slots)")
    scheduled = uploader.schedule_day(assume_yes=True)
    console.print(f"\n[bold green]Batch complete! Successfully processed and scheduled {scheduled} video(s).[/]")


if __name__ == "__main__":
    run_batch()
