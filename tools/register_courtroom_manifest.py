import os
import sys
import json
import sqlite3
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
WORKDIR = ROOT / "workdir" / "courtroom"
OUTPUT_DIR = ROOT / "output" / "courtroom"

# 20 clean courtroom shorts config
CLIPS_CONFIG = [
    {
        "id": "court_01",
        "title": "Woman's Shocking Speeding Confession Stuns Judge Caprio! 🚗😂 #shorts",
        "description": "Watch how long this woman has been speeding in Judge Frank Caprio's courtroom! Pure comedy and wholesome justice. #caughtinprovidence #courtroom #judgecaprio #funny",
        "duration": 19.5
    },
    {
        "id": "court_02",
        "title": "Little Kid Makes Whole Courtroom Burst Out Laughing! 😂❤️ #shorts",
        "description": "Judge Caprio lets the kid decide his parent's ticket penalty! The ending is priceless. #judgefrankcaprio #caughtinprovidence #court #wholesome",
        "duration": 18.0
    },
    {
        "id": "court_03",
        "title": "Police Officers Make The Craziest Sounds In Court! 🚨😂 #shorts",
        "description": "These officers explain the car sound in the most hilarious way possible to the judge! #funny #police #courtroom #prank",
        "duration": 21.0
    },
    {
        "id": "court_04",
        "title": "Judge Mathis Literally Cannot Keep A Straight Face! 😭⚖️ #shorts",
        "description": "Judge Mathis reacts to the most ridiculous excuse he's ever heard in 20 years on the bench! #judgemathis #courtroom #comedy #funnyreels",
        "duration": 42.0
    },
    {
        "id": "court_05",
        "title": "He Denied Everything Until The Judge Played The Tape! 📹😳 #shorts",
        "description": "Always check if there are cameras! Caught red-handed in Judge Frank Caprio's courtroom. #caughtinprovidence #exposed #courtroom #justice",
        "duration": 45.0
    },
    {
        "id": "court_06",
        "title": "The Moment The Defendant Realized There Was Video Proof! 🤦‍♂️😂 #shorts",
        "description": "Caught In Providence peak moment: the instant regret on his face when the evidence is presented! #court #caughtinprovidence #judgecaprio #funny",
        "duration": 44.0
    },
    {
        "id": "court_07",
        "title": "Judge Mathis Savagely Roasts Both Sides In Dispute! 🔥😂 #shorts",
        "description": "Judge Mathis has zero patience for nonsense today! Savage courtroom clapback. #judgemathis #court #clapback #roasted",
        "duration": 39.0
    },
    {
        "id": "court_08",
        "title": "Judge Mathis Calls Out Ridiculous Claim On The Bench! 🛑😂 #shorts",
        "description": "When you think you can outsmart Judge Mathis... and fail immediately! #courtroomdrama #judgemathis #funnyvideos",
        "duration": 39.0
    },
    {
        "id": "court_09",
        "title": "Judge's Face Says It All! Most Bizarre Civil Dispute Ever 🤯⚖️ #shorts",
        "description": "Step inside the courtroom where arguments turn into pure comedy! Unbelievable reactions from the judge. #divorcecourt #courtcomedy #viralshorts",
        "duration": 44.0
    },
    {
        "id": "court_10",
        "title": "When The Lawyer Confused Johnny Depp In Court 😂🍿 #shorts",
        "description": "Johnny Depp's witty answers left the entire courtroom in stitches! Legendary legal exchange. #johnnydepp #courtroom #funny #trial",
        "duration": 38.0
    },
    {
        "id": "court_11",
        "title": "Johnny Depp's Savage 3-Second Response To Accusation! 💀😂 #shorts",
        "description": "Even the judge had to smile at this answer! Iconic courtroom testimony. #johnnydepp #viralreels #court #savage",
        "duration": 38.0
    },
    {
        "id": "court_12",
        "title": "Lawyer Objects To His Own Question In Court! 🤦‍♂️🤣 #shorts",
        "description": "The exact moment the lawyer realized what he just said! Courtroom comedy gold. #courtroomdrama #trial #depp #funnyclips",
        "duration": 40.0
    },
    {
        "id": "court_13",
        "title": "Everyone In The Courtroom Laughed At This Testimony! 😂⚖️ #shorts",
        "description": "Pure comedy timing under oath! Best moments from the viral courtroom trial. #johnnydepp #comedy #court #testimony",
        "duration": 42.0
    },
    {
        "id": "court_14",
        "title": "Couple Sues Over Bizarre Living Expenses In Court! 💸🤯 #shorts",
        "description": "Wait until you hear what she billed him for! The judge couldn't believe her ears. #divorcecourt #pettyrevenge #drama #funnycourt",
        "duration": 40.0
    },
    {
        "id": "court_15",
        "title": "Judge Calls Out Petty Civil Lawsuit On The Spot! 🛑😂 #shorts",
        "description": "You cannot sue your ex over groceries! The judge puts her foot down in hilarious fashion. #courtroom #petty #judgelynntoler #justice",
        "duration": 40.0
    },
    {
        "id": "court_16",
        "title": "He Brought Receipts For Every Single Dime! 🧾😱 #shorts",
        "description": "The most prepared man in courtroom history brings a binder full of receipts! #receipts #exposed #divorcecourt #hilarious",
        "duration": 40.0
    },
    {
        "id": "court_17",
        "title": "The Judge Reads The Text Messages Out Loud! 📱💀 #shorts",
        "description": "Never send texts you wouldn't want a federal judge reading in public! Instant regret. #textmessages #court #exposed #drama",
        "duration": 40.0
    },
    {
        "id": "court_18",
        "title": "She Cut His Clothes In Half Before The Trial! ✂️👔 #shorts",
        "description": "Suing for property destruction: when petty revenge goes way too far in civil court! #pettyrevenge #lawsuit #divorcecourt #comedy",
        "duration": 40.0
    },
    {
        "id": "court_19",
        "title": "He Hit Her With A Counterclaim Nobody Saw Coming! 💥⚖️ #shorts",
        "description": "Uno reverse card played in court! The defendant turns the entire case around. #unoreverse #courtroom #counterclaim #verdict",
        "duration": 40.0
    },
    {
        "id": "court_20",
        "title": "The Final Verdict Left Both Of Them Speechless! ⚖️🤐 #shorts",
        "description": "The judge delivers final justice: case dismissed with extreme prejudice! #verdict #finaljudgement #divorcecourt #justice",
        "duration": 40.0
    }
]

conn = sqlite3.connect(ROOT / "factory.db")
c = conn.cursor()

# Ensure source exists
c.execute("SELECT id FROM sources WHERE channel = 'Court Unfiltered Daily'")
src_row = c.fetchone()
if src_row:
    court_source_id = src_row[0]
else:
    c.execute("""
        INSERT INTO sources (channel, title, url, video_path, transcript_json, created_at)
        VALUES ('Court Unfiltered Daily', 'Court Unfiltered Civil Disputes', 'https://facebook.com/caughtinprovidence', '', '{}', datetime('now'))
    """)
    court_source_id = c.lastrowid
    conn.commit()

print(f"Court source ID: {court_source_id}")

rendered_shorts = []
for idx, cfg in enumerate(CLIPS_CONFIG):
    short_num = idx + 1
    out_mp4 = OUTPUT_DIR / f"clean_court_short_{short_num:02d}.mp4"
    if not out_mp4.exists():
        print(f"Warning: {out_mp4} not found!")
        continue
    
    # Check if clip already registered
    c.execute("SELECT id FROM clips WHERE rendered_path = ?", (str(out_mp4),))
    existing = c.fetchone()
    if existing:
        clip_id = existing[0]
        print(f"Short #{short_num:02d} already registered as clip_id {clip_id}")
    else:
        c.execute("""
            INSERT INTO clips (
                source_id, start, end, title, reason, score, caption, hashtags, 
                status, rendered_path, created_at, kind
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            court_source_id,
            0.0,
            cfg["duration"],
            cfg["title"],
            "Clean PG Civil Courtroom Dramatic Moment (Zero 13+)",
            95.0,
            cfg["description"],
            '["#shorts", "#courtroom", "#viral", "#judgecaprio", "#judgemathis"]',
            'edited',
            str(out_mp4),
            datetime.now().isoformat(),
            'courtroom'
        ))
        clip_id = c.lastrowid
        print(f"Short #{short_num:02d} registered as new clip_id {clip_id}")
    
    rendered_shorts.append({
        "num": short_num,
        "clip_id": clip_id,
        "title": cfg["title"],
        "description": cfg["description"],
        "path": str(out_mp4),
        "duration": cfg["duration"]
    })

conn.commit()
conn.close()

print(f"\nSuccessfully registered {len(rendered_shorts)} courtroom shorts into factory.db!")

# Update schedule_manifest.json
manifest_path = ROOT / "schedule_manifest.json"
if manifest_path.exists():
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    court_idx = 0
    updated_slots = 0
    for entry in manifest:
        if entry.get("day_type") == "Courtroom":
            if court_idx < len(rendered_shorts):
                short_info = rendered_shorts[court_idx]
                entry["clip_id"] = short_info["clip_id"]
                entry["title"] = short_info["title"]
                entry["file"] = short_info["path"]
                court_idx += 1
                updated_slots += 1

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Updated {updated_slots} Courtroom schedule slots in schedule_manifest.json!")

with open(WORKDIR / "rendered_manifest.json", "w", encoding="utf-8") as f:
    json.dump(rendered_shorts, f, indent=2)
print("Saved workdir/courtroom/rendered_manifest.json")
