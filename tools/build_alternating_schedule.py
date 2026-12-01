import sys
import json
from pathlib import Path
from datetime import datetime, date, timedelta, timezone

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db

ist = timezone(timedelta(hours=5, minutes=30))

# Tomorrow is 2026-11-30
start_date = date(2026, 11, 30)

with db.conn() as c:
    # Fetch all edited Hindi clips
    hindi_rows = c.execute("""
        SELECT c.id, c.title, s.channel 
        FROM clips c JOIN sources s ON c.source_id = s.id 
        WHERE c.status='edited' AND (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%')
        ORDER BY c.id ASC
    """).fetchall()

    # Fetch all edited English clips
    english_rows = c.execute("""
        SELECT c.id, c.title, s.channel 
        FROM clips c JOIN sources s ON c.source_id = s.id 
        WHERE c.status='edited' AND (s.channel LIKE '%rogan%' OR s.channel LIKE '%ceo%')
        ORDER BY c.id ASC
    """).fetchall()

hindi_clips = [dict(zip(["id", "title", "channel"], r)) for r in hindi_rows]
english_clips = [dict(zip(["id", "title", "channel"], r)) for r in english_rows]

print(f"Loaded {len(hindi_clips)} Hindi podcast clips and {len(english_clips)} English podcast clips.")

manifest = []
curr_date = start_date

h_idx = 0
e_idx = 0
day_num = 1

# Generate schedule until we exhaust clips (alternating Podcast Day vs Courtroom Day)
while h_idx < len(hindi_clips) or e_idx < len(english_clips):
    is_podcast_day = (day_num % 2 != 0) # Odd days: Podcast, Even days: Courtroom
    
    if is_podcast_day:
        # Slot 1: 12:00 PM Hindi
        if h_idx < len(hindi_clips):
            h_clip = hindi_clips[h_idx]
            dt_12 = datetime(curr_date.year, curr_date.month, curr_date.day, 12, 0, tzinfo=ist)
            manifest.append({
                "day_type": "Podcast",
                "slot": dt_12.strftime("%Y-%m-%d 12:00 PM IST"),
                "slot_iso": dt_12.isoformat(),
                "clip_id": h_clip["id"],
                "title": h_clip["title"],
                "language": "Hindi",
                "channel": h_clip["channel"],
                "file": str(ROOT / "output" / f"clip_{h_clip['id']}.mp4")
            })
            h_idx += 1
            
        # Slot 2: 09:00 PM English
        if e_idx < len(english_clips):
            e_clip = english_clips[e_idx]
            dt_21 = datetime(curr_date.year, curr_date.month, curr_date.day, 21, 0, tzinfo=ist)
            manifest.append({
                "day_type": "Podcast",
                "slot": dt_21.strftime("%Y-%m-%d 09:00 PM IST"),
                "slot_iso": dt_21.isoformat(),
                "clip_id": e_clip["id"],
                "title": e_clip["title"],
                "language": "English",
                "channel": e_clip["channel"],
                "file": str(ROOT / "output" / f"clip_{e_clip['id']}.mp4")
            })
            e_idx += 1
    else:
        # Courtroom Day
        dt_12 = datetime(curr_date.year, curr_date.month, curr_date.day, 12, 0, tzinfo=ist)
        dt_21 = datetime(curr_date.year, curr_date.month, curr_date.day, 21, 0, tzinfo=ist)
        manifest.append({
            "day_type": "Courtroom",
            "slot": dt_12.strftime("%Y-%m-%d 12:00 PM IST"),
            "slot_iso": dt_12.isoformat(),
            "clip_id": None,
            "title": "[Courtroom Short 1 - PG Clean Civil Dispute]",
            "language": "English",
            "channel": "Court Unfiltered Daily",
            "file": None
        })
        manifest.append({
            "day_type": "Courtroom",
            "slot": dt_21.strftime("%Y-%m-%d 09:00 PM IST"),
            "slot_iso": dt_21.isoformat(),
            "clip_id": None,
            "title": "[Courtroom Short 2 - PG Clean Civil Dispute]",
            "language": "English",
            "channel": "Court Unfiltered Daily",
            "file": None
        })

    curr_date += timedelta(days=1)
    day_num += 1

out_manifest_path = ROOT / "schedule_manifest.json"
out_manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"\n==========================================")
print(f"SUCCESS! New Alternating Schedule Manifest Generated:")
print(f"Total Slots: {len(manifest)} across {day_num-1} days")
print(f"Schedule window: {manifest[0]['slot']} -> {manifest[-1]['slot']}")
print(f"Podcast Days (12pm Hindi, 9pm English): {day_num // 2} days")
print(f"Courtroom Days (12pm & 9pm): {day_num // 2} days")
print(f"==========================================")
