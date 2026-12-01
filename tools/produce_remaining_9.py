"""Produce and schedule the remaining 9 clips (total 20 videos)
alternating turn-by-turn (Hindi <-> English) daily at 12:00 PM and 6:00 PM IST.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from rich.table import Table

from factory import db, notify
from factory.config import ROOT, cfg
from factory.agents import editor, finishing_editor, uploader
from factory.utils import hinglish

console = Console()

# Target 9 clips in turn-by-turn order:
# Slot 1 (Sun 18:00 IST): English - Clip 10 (DOAC)
# Slot 2 (Mon 12:00 IST): Hindi   - Clip 21 (TRS Vinay Shah)
# Slot 3 (Mon 18:00 IST): Hindi   - Clip 26 (TRS Vinay Shah)
# Slot 4 (Tue 12:00 IST): English - Clip 12 (DOAC)
# Slot 5 (Tue 18:00 IST): English - Clip 13 (DOAC)
# Slot 6 (Wed 12:00 IST): Hindi   - Clip 28 (TRS Mythpat)
# Slot 7 (Wed 18:00 IST): Hindi   - Clip 29 (TRS Mythpat)
# Slot 8 (Thu 12:00 IST): English - Clip 19 (DOAC)
# Slot 9 (Thu 18:00 IST): English - Clip 16 (JRE)
TARGET_CLIP_SEQUENCE = [10, 21, 26, 12, 13, 28, 29, 19, 16]

UPDATES = {
    28: {
        "start": 441.5,
        "end": 465.0,
        "title": "24 HOURS to Explore RDR2 Map — GTA 6 Will Be BIGGER",
    },
    29: {
        "start": 338.5,
        "end": 362.0,
        "title": "Girlfriends EVERYWHERE Jealous of Lucia in GTA 6",
    },
}


def prepare_clips():
    console.rule("[bold cyan]Step 1: Preparing DB & Timestamps for Remaining Clips[/]")
    # Remove old short render of clip 28 if it exists
    old_28 = ROOT / "output" / "clip_28.mp4"
    if old_28.exists() and old_28.stat().st_size < 5_000_000:
        old_28.unlink()
        qa_28 = ROOT / "output" / "clip_28.qa.md"
        if qa_28.exists():
            qa_28.unlink()

    with db.conn() as c:
        for cid, data in UPDATES.items():
            c.execute(
                "UPDATE clips SET start=?, end=?, title=?, status='approved' WHERE id=?",
                (data["start"], data["end"], data["title"], cid)
            )
            console.print(f"  [green]✓ Updated clip {cid} timing: {data['start']}s - {data['end']}s[/]")

        for cid in TARGET_CLIP_SEQUENCE:
            out_file = ROOT / "output" / f"clip_{cid}.mp4"
            if out_file.exists() and out_file.stat().st_size > 1_000_000 and cid not in (28, 26, 29):
                c.execute("UPDATE clips SET status='edited', rendered_path=? WHERE id=?", (str(out_file), cid))
                console.print(f"  [dim]Clip {cid} already rendered ({out_file.name}) — marked 'edited'[/]")
            else:
                c.execute("UPDATE clips SET status='approved' WHERE id=?", (cid,))
                console.print(f"  [green]✓ Approved clip {cid} for production[/]")


def render_approved():
    console.rule("[bold magenta]Step 2: Rendering Clips (Widescreen Blur Reframe + Roman Hinglish)[/]")
    for cid in TARGET_CLIP_SEQUENCE:
        clip = db.clip_by_id(cid)
        if clip["status"] == "edited":
            out_file = Path(clip["rendered_path"] or "")
            if out_file.exists() and out_file.stat().st_size > 1_000_000:
                console.print(f"  [dim]Clip {cid} already rendered: {out_file.name}[/]")
                continue

        console.print(f"\n[bold yellow]Rendering Clip {cid}: {clip['title']}[/]")
        start_t = time.time()
        try:
            out = editor.edit_clip(clip)
            db.set_clip_status(cid, "edited", rendered_path=str(out))
            elapsed = time.time() - start_t
            console.print(f"  [green]✓ Clip {cid} rendered in {elapsed:.1f}s → {Path(out).name}[/]")
        except Exception as ex:
            console.print(f"  [red]✗ Error rendering clip {cid}: {ex}[/]")
            raise


def review_clips():
    console.rule("[bold cyan]Step 3: Finishing Editor QA Pass[/]")
    finishing_editor.finish_all()
    finishing_editor.ensure_floor()
    console.print("  [green]✓ QA pass complete.[/]")


def schedule_on_youtube():
    console.rule("[bold green]Step 4: Scheduling 9 Clips on YouTube (12:00 & 18:00 IST Turn-by-Turn)[/]")
    times = cfg.get("uploader.post_times", ["12:00", "18:00"])
    taken = uploader._taken_slots()
    slots = uploader._next_slots(len(TARGET_CLIP_SEQUENCE), times, taken=taken)
    platforms = cfg.get("uploader.platforms", ["youtube"])

    console.print(f"  [dim]Existing taken slots on YouTube: {len(taken)}[/]")
    console.print(f"  [dim]Allocated {len(slots)} new slots starting from: {slots[0].strftime('%a %d %b %H:%M %Z')}[/]")

    scheduled_count = 0
    for idx, cid in enumerate(TARGET_CLIP_SEQUENCE):
        clip = db.clip_by_id(cid)
        when = slots[idx]
        slot_str = when.strftime("%a %d %b %H:%M IST")

        # Check if already uploaded
        if db.uploaded_to(cid, "youtube"):
            console.print(f"  [dim]Clip {cid} already uploaded to YouTube — skipping[/]")
            continue

        console.print(f"\n[bold cyan]Uploading Clip {cid}:[/] '{clip['title']}' for [bold yellow]{slot_str}[/]")
        try:
            res = uploader.upload_youtube(clip, publish_at=when)
            db.record_upload(cid, "youtube", res["external_id"], res["url"])

            # Export for TikTok and Instagram
            for p in platforms:
                if p != "youtube":
                    r = uploader.export_for_scheduler(clip, p)
                    db.record_upload(cid, p, r["external_id"], r["url"])

            db.set_clip_status(cid, "uploaded")
            scheduled_count += 1
            console.print(f"  [green]✓ Scheduled on YouTube:[/] {res['url']} ({slot_str})")
            notify.notify(f"Scheduled for {slot_str}", clip["title"], res["url"])
        except Exception as ex:
            console.print(f"  [red]✗ Upload failed for clip {cid}: {ex}[/]")
            raise

    console.print(f"\n[bold green]✓ Successfully scheduled {scheduled_count} new clips on YouTube![/]")


def print_summary():
    console.rule("[bold yellow]COMPLETE PRODUCTION & SCHEDULE SUMMARY (20 VIDEOS)[/]")
    table = Table(title="Channel Production Schedule (All 20 Videos)")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Clip ID", justify="right")
    table.add_column("Language", style="bold")
    table.add_column("Title", style="white")
    table.add_column("Status", style="green")
    table.add_column("YouTube Link", style="blue")

    with db.conn() as c:
        rows = c.execute("""
            SELECT c.id, c.title, c.status, u.url, s.channel, s.title as stitle
            FROM clips c
            LEFT JOIN uploads u ON c.id = u.clip_id AND u.platform = 'youtube'
            LEFT JOIN sources s ON c.source_id = s.id
            WHERE c.status IN ('uploaded', 'edited')
            ORDER BY u.id ASC, c.id ASC
        """).fetchall()

    for idx, r in enumerate(rows, 1):
        ch = (r["channel"] or "").lower()
        st = (r["stitle"] or "").lower()
        is_hi = any(k in f"{ch} {st}" for k in ["ranveer", "rajshamani", "beerbiceps", "hindi"])
        lang = "Hindi" if is_hi else "English"
        table.add_row(
            str(idx),
            str(r["id"]),
            f"[{'yellow' if lang == 'Hindi' else 'cyan'}]{lang}[/]",
            r["title"][:45] + ("..." if len(r["title"]) > 45 else ""),
            r["status"],
            r["url"] or "Pending",
        )

    console.print(table)
    console.print(f"\n[bold green]Total Videos in Production/Live: {len(rows)} / 20[/]")


def main():
    prepare_clips()
    render_approved()
    review_clips()
    schedule_on_youtube()
    print_summary()


if __name__ == "__main__":
    main()
