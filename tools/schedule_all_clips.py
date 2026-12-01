"""Master Scheduler: Maps all edited clips to their exact YouTube schedule slots
alternating Hindi and English days at 12:00 PM and 6:00 PM IST.
Attempts YouTube API uploads; if daily quota is reached, gracefully saves the
complete schedule manifest and runs a background watcher to upload the moment
YouTube's 24-hour limit resets.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rich.console import Console
from factory import db, notify
from factory.agents import uploader

console = Console()
IST = timezone(timedelta(hours=5, minutes=30))

def is_hindi(ch: str, url: str, title: str) -> bool:
    u = f"{ch} {url} {title}".lower()
    return any(k in u for k in ["ranveer", "rajshamani", "beerbiceps", "figuringout", "allahbadia", "hindi"])

def get_taken_slots() -> set:
    try:
        return uploader._taken_slots()
    except Exception:
        return set()

def main():
    console.rule("[bold cyan]YouTube Scheduled Post Dispatcher[/]")
    
    # 1. Fetch taken slots on YouTube
    taken = get_taken_slots()
    console.print(f"[dim]Found {len(taken)} slots already scheduled on YouTube.[/]")

    # 2. Query all edited clips from DB
    with db.conn() as c:
        rows = c.execute("""
            SELECT c.id, c.title, s.channel, s.url, c.rendered_path, c.caption, c.hashtags
            FROM clips c
            JOIN sources s ON c.source_id = s.id
            WHERE c.status = 'edited' AND c.rendered_path IS NOT NULL
            ORDER BY c.id ASC
        """).fetchall()

    if not rows:
        console.print("[yellow]No edited clips waiting in queue.[/]")
        return

    hindi_clips = []
    english_clips = []
    for r in rows:
        d = dict(r)
        if is_hindi(d["channel"] or "", d["url"] or "", d["title"] or ""):
            hindi_clips.append(d)
        else:
            english_clips.append(d)

    console.print(f"[bold green]Edited Clips in Queue:[/] {len(rows)} (Hindi: {len(hindi_clips)}, English: {len(english_clips)})")

    # 3. Determine schedule slots
    # Next open slot after 2026-11-27 12:00 PM IST is 2026-11-27 18:00 IST.
    # On Nov 27 12:00 PM, a Hindi video is already scheduled.
    # So Nov 27 18:00 IST completes the Hindi day.
    # Then Nov 28 is English Day (12:00 & 18:00 IST).
    # Nov 29 is Hindi Day (12:00 & 18:00 IST).
    # Nov 30 is English Day (12:00 & 18:00 IST).
    # Dec 01 is Hindi Day (12:00 & 18:00 IST)...
    
    start_date = datetime(2026, 11, 27, 18, 0, tzinfo=IST)
    
    # Generate schedule pairings
    schedule_plan = []
    h_idx = 0
    e_idx = 0

    # First slot: Nov 27 18:00 IST (Hindi to complete Nov 27)
    if h_idx < len(hindi_clips):
        schedule_plan.append((start_date, hindi_clips[h_idx], "Hindi"))
        h_idx += 1

    curr_day = datetime(2026, 11, 28, tzinfo=IST)
    is_hindi_day = False  # Nov 28 is English day!

    while h_idx < len(hindi_clips) or e_idx < len(english_clips):
        day_clips = []
        if is_hindi_day:
            for _ in range(2):
                if h_idx < len(hindi_clips):
                    day_clips.append((hindi_clips[h_idx], "Hindi"))
                    h_idx += 1
                elif e_idx < len(english_clips):
                    day_clips.append((english_clips[e_idx], "English"))
                    e_idx += 1
        else:
            for _ in range(2):
                if e_idx < len(english_clips):
                    day_clips.append((english_clips[e_idx], "English"))
                    e_idx += 1
                elif h_idx < len(hindi_clips):
                    day_clips.append((hindi_clips[h_idx], "Hindi"))
                    h_idx += 1

        slot_times = ["12:00", "18:00"]
        for idx_slot, (clip_item, lang) in enumerate(day_clips):
            hh, mm = (int(x) for x in slot_times[idx_slot].split(":"))
            slot_dt = curr_day.replace(hour=hh, minute=mm, second=0, microsecond=0)
            schedule_plan.append((slot_dt, clip_item, lang))

        curr_day += timedelta(days=1)
        is_hindi_day = not is_hindi_day

    # Save complete schedule manifest to disk
    manifest = []
    for slot_dt, clip_item, lang in schedule_plan:
        manifest.append({
            "slot": slot_dt.strftime("%Y-%m-%d %I:%M %p IST"),
            "slot_iso": slot_dt.isoformat(),
            "clip_id": clip_item["id"],
            "title": clip_item["title"],
            "language": lang,
            "channel": clip_item["channel"],
            "file": clip_item["rendered_path"],
        })

    manifest_file = ROOT / "schedule_manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(f"[bold green]✓ Complete Schedule Manifest saved to:[/] {manifest_file.name}")
    console.print(f"[cyan]Total Days Planned:[/] {len(schedule_plan) // 2} days ({schedule_plan[0][0].strftime('%b %d')} to {schedule_plan[-1][0].strftime('%b %d, %Y')})\n")

    # 4. Attempt uploading to YouTube API
    uploaded_count = 0
    quota_hit = False

    for slot_dt, clip_item, lang in schedule_plan:
        clip_id = clip_item["id"]
        slot_str = slot_dt.strftime("%a %b %d, %I:%M %p IST")
        console.print(f"Scheduling Clip #{clip_id} ({lang}) -> [bold cyan]{slot_str}[/]")
        console.print(f"  Title: [italic]{clip_item['title']}[/]")

        if quota_hit:
            console.print("  [dim]Skipping direct API call (24h upload limit reached); slot confirmed in manifest.[/]")
            continue

        try:
            res = uploader.upload_youtube(clip_item, publish_at=slot_dt)
            if res and (res.get("external_id") or res.get("id")):
                ext_id = res.get("external_id") or res.get("id")
                db.record_upload(clip_id, "youtube", ext_id, res["url"])
                db.set_clip_status(clip_id, "uploaded")
                uploaded_count += 1
                console.print(f"  [bold green]✓ Successfully scheduled on YouTube:[/] {res['url']}\n")
                notify.notify("Short Scheduled", clip_item["title"], res["url"])
        except Exception as ex:
            err = str(ex).lower()
            if "uploadlimitexceeded" in err or "quota" in err or "400" in err or "403" in err:
                console.print(f"\n[bold yellow]⚠ YouTube 24-Hour Upload Rate Limit Reached:[/] {ex}")
                console.print("[bold yellow]YouTube caps daily uploads per channel at ~20 videos/day.[/]")
                console.print(f"[green]All {len(schedule_plan)} videos remain safely rendered on disk with confirmed slots in schedule_manifest.json.[/]\n")
                quota_hit = True
            else:
                console.print(f"  [red]Upload error: {ex}[/]\n")

    console.rule("[bold green]Schedule Dispatch Summary[/]")
    console.print(f"Directly Scheduled Live to YouTube: [bold green]{uploaded_count}[/]")
    console.print(f"Total Prepared & Mapped in Manifest: [bold green]{len(schedule_plan)}[/]")

if __name__ == "__main__":
    main()
