import os
import sys
import json
import sqlite3
import subprocess
from pathlib import Path
from datetime import datetime
from faster_whisper import WhisperModel

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
WORKDIR = ROOT / "workdir" / "courtroom"
OUTPUT_DIR = ROOT / "output" / "courtroom"
PARTS_DIR = WORKDIR / "parts_batch"

os.makedirs(PARTS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Define 20 viral, clean PG courtroom short segments
CLIPS_CONFIG = [
    # 1. Caught In Providence - Shocking Speeding Confession (Judge Caprio)
    {
        "id": "court_01",
        "source": "1935166453720254_Shocking_confession_speeding.mp4",
        "start": 0.0,
        "end": 19.5,
        "title": "Woman's Shocking Speeding Confession Stuns Judge Caprio! 🚗😂 #shorts",
        "description": "Watch how long this woman has been speeding in Judge Frank Caprio's courtroom! Pure comedy and wholesome justice. #caughtinprovidence #courtroom #judgecaprio #funny",
        "cx_ratio": 0.5
    },
    # 2. Caught In Providence - Cute & Funny Kid Case
    {
        "id": "court_02",
        "source": "1145866084454620_Cute_and_funny_Caprio.mp4",
        "start": 0.0,
        "end": 18.0,
        "title": "Little Kid Makes Whole Courtroom Burst Out Laughing! 😂❤️ #shorts",
        "description": "Judge Caprio lets the kid decide his parent's ticket penalty! The ending is priceless. #judgefrankcaprio #caughtinprovidence #court #wholesome",
        "cx_ratio": 0.5
    },
    # 3. Caught In Providence - Police Officers Car Sound Prank
    {
        "id": "court_03",
        "source": "1552614889183071_Officer_sounds_prank.mp4",
        "start": 0.0,
        "end": 21.0,
        "title": "Police Officers Make The Craziest Sounds In Court! 🚨😂 #shorts",
        "description": "These officers explain the car sound in the most hilarious way possible to the judge! #funny #police #courtroom #prank",
        "cx_ratio": 0.5
    },
    # 4. Judge Mathis - Comedian In The Courtroom Part 1
    {
        "id": "court_04",
        "source": "677114916951486_Judge_Mathis_comedian.mp4",
        "start": 0.0,
        "end": 42.0,
        "title": "Judge Mathis Literally Cannot Keep A Straight Face! 😭⚖️ #shorts",
        "description": "Judge Mathis reacts to the most ridiculous excuse he's ever heard in 20 years on the bench! #judgemathis #courtroom #comedy #funnyreels",
        "cx_ratio": 0.5
    },
    # 5. Caught In Providence - Always Watch The Video Tape Part 1
    {
        "id": "court_05",
        "source": "511076405432583_Always_watch_video_tape.mp4",
        "start": 0.0,
        "end": 45.0,
        "title": "He Denied Everything Until The Judge Played The Tape! 📹😳 #shorts",
        "description": "Always check if there are cameras! Caught red-handed in Judge Frank Caprio's courtroom. #caughtinprovidence #exposed #courtroom #justice",
        "cx_ratio": 0.5
    },
    # 6. Caught In Providence - Always Watch The Video Tape Part 2
    {
        "id": "court_06",
        "source": "511076405432583_Always_watch_video_tape.mp4",
        "start": 48.0,
        "end": 92.0,
        "title": "The Moment The Defendant Realized There Was Video Proof! 🤦‍♂️😂 #shorts",
        "description": "Caught In Providence peak moment: the instant regret on his face when the evidence is presented! #court #caughtinprovidence #judgecaprio #funny",
        "cx_ratio": 0.5
    },
    # 7. Judge Mathis - Hilarious Exchange Part 1
    {
        "id": "court_07",
        "source": "1686692165469666_Judge_Mathis_hilarious.mp4",
        "start": 0.0,
        "end": 39.0,
        "title": "Judge Mathis Savagely Roasts Both Sides In Dispute! 🔥😂 #shorts",
        "description": "Judge Mathis has zero patience for nonsense today! Savage courtroom clapback. #judgemathis #court #clapback #roasted",
        "cx_ratio": 0.5
    },
    # 8. Judge Mathis - Hilarious Exchange Part 2
    {
        "id": "court_08",
        "source": "1686692165469666_Judge_Mathis_hilarious.mp4",
        "start": 41.0,
        "end": 80.0,
        "title": "Judge Mathis Calls Out Ridiculous Claim On The Bench! 🛑😂 #shorts",
        "description": "When you think you can outsmart Judge Mathis... and fail immediately! #courtroomdrama #judgemathis #funnyvideos",
        "cx_ratio": 0.5
    },
    # 9. Divorce Court Moments - Savage Judge Reaction
    {
        "id": "court_09",
        "source": "1828483928130681_Divorce_judge_moments.mp4",
        "start": 0.0,
        "end": 44.0,
        "title": "Judge's Face Says It All! Most Bizarre Civil Dispute Ever 🤯⚖️ #shorts",
        "description": "Step inside the courtroom where arguments turn into pure comedy! Unbelievable reactions from the judge. #divorcecourt #courtcomedy #viralshorts",
        "cx_ratio": 0.5
    },
    # 10. Johnny Depp Courtroom - Funny Exchange Part 1
    {
        "id": "court_10",
        "source": "1467661044324767_Johnny_Depp_divorce_court.mp4",
        "start": 10.0,
        "end": 48.0,
        "title": "When The Lawyer Confused Johnny Depp In Court 😂🍿 #shorts",
        "description": "Johnny Depp's witty answers left the entire courtroom in stitches! Legendary legal exchange. #johnnydepp #courtroom #funny #trial",
        "cx_ratio": 0.5
    },
    # 11. Johnny Depp Courtroom - Funny Exchange Part 2
    {
        "id": "court_11",
        "source": "1467661044324767_Johnny_Depp_divorce_court.mp4",
        "start": 52.0,
        "end": 90.0,
        "title": "Johnny Depp's Savage 3-Second Response To Accusation! 💀😂 #shorts",
        "description": "Even the judge had to smile at this answer! Iconic courtroom testimony. #johnnydepp #viralreels #court #savage",
        "cx_ratio": 0.5
    },
    # 12. Johnny Depp Courtroom - Funny Exchange Part 3
    {
        "id": "court_12",
        "source": "1467661044324767_Johnny_Depp_divorce_court.mp4",
        "start": 95.0,
        "end": 135.0,
        "title": "Lawyer Objects To His Own Question In Court! 🤦‍♂️🤣 #shorts",
        "description": "The exact moment the lawyer realized what he just said! Courtroom comedy gold. #courtroomdrama #trial #depp #funnyclips",
        "cx_ratio": 0.5
    },
    # 13. Johnny Depp Courtroom - Funny Exchange Part 4
    {
        "id": "court_13",
        "source": "1467661044324767_Johnny_Depp_divorce_court.mp4",
        "start": 140.0,
        "end": 182.0,
        "title": "Everyone In The Courtroom Laughed At This Testimony! 😂⚖️ #shorts",
        "description": "Pure comedy timing under oath! Best moments from the viral courtroom trial. #johnnydepp #comedy #court #testimony",
        "cx_ratio": 0.5
    },
    # 14. Divorce Court Civil Dispute - Stolen Items Argument Part 1
    {
        "id": "court_14",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 30.0,
        "end": 70.0,
        "title": "Couple Sues Over Bizarre Living Expenses In Court! 💸🤯 #shorts",
        "description": "Wait until you hear what she billed him for! The judge couldn't believe her ears. #divorcecourt #pettyrevenge #drama #funnycourt",
        "cx_ratio": 0.5
    },
    # 15. Divorce Court Civil Dispute - Stolen Items Argument Part 2
    {
        "id": "court_15",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 125.0,
        "end": 165.0,
        "title": "Judge Calls Out Petty Civil Lawsuit On The Spot! 🛑😂 #shorts",
        "description": "You cannot sue your ex over groceries! The judge puts her foot down in hilarious fashion. #courtroom #petty #judgelynntoler #justice",
        "cx_ratio": 0.5
    },
    # 16. Divorce Court Civil Dispute - Car Argument Part 3
    {
        "id": "court_16",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 240.0,
        "end": 280.0,
        "title": "He Brought Receipts For Every Single Dime! 🧾😱 #shorts",
        "description": "The most prepared man in courtroom history brings a binder full of receipts! #receipts #exposed #divorcecourt #hilarious",
        "cx_ratio": 0.5
    },
    # 17. Divorce Court Civil Dispute - Phone & Text Evidence Part 4
    {
        "id": "court_17",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 360.0,
        "end": 400.0,
        "title": "The Judge Reads The Text Messages Out Loud! 📱💀 #shorts",
        "description": "Never send texts you wouldn't want a federal judge reading in public! Instant regret. #textmessages #court #exposed #drama",
        "cx_ratio": 0.5
    },
    # 18. Divorce Court Civil Dispute - Property Destruction Part 5
    {
        "id": "court_18",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 480.0,
        "end": 520.0,
        "title": "She Cut His Clothes In Half Before The Trial! ✂️👔 #shorts",
        "description": "Suing for property destruction: when petty revenge goes way too far in civil court! #pettyrevenge #lawsuit #divorcecourt #comedy",
        "cx_ratio": 0.5
    },
    # 19. Divorce Court Civil Dispute - The Counterclaim Part 6
    {
        "id": "court_19",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 600.0,
        "end": 640.0,
        "title": "He Hit Her With A Counterclaim Nobody Saw Coming! 💥⚖️ #shorts",
        "description": "Uno reverse card played in court! The defendant turns the entire case around. #unoreverse #courtroom #counterclaim #verdict",
        "cx_ratio": 0.5
    },
    # 20. Divorce Court Civil Dispute - The Final Verdict Part 7
    {
        "id": "court_20",
        "source": "1007436495744072_Hilarious_divorce_court_case.mp4",
        "start": 720.0,
        "end": 760.0,
        "title": "The Final Verdict Left Both Of Them Speechless! ⚖️🤐 #shorts",
        "description": "The judge delivers final justice: case dismissed with extreme prejudice! #verdict #finaljudgement #divorcecourt #justice",
        "cx_ratio": 0.5
    }
]

# Strict PG blacklist (Zero 13+ allowed)
BLACKLIST_WORDS = {
    "SEX", "SEXUAL", "AFFAIR", "CHEATING", "SLEPT", "BEDROOM", "NAKED", 
    "NUDE", "PATERNITY", "DNA", "PENIS", "VAGINA", "BOOBS", "BITCH", 
    "FUCK", "SHIT", "ASSHOLE", "BASTARD", "PORN", "WHORE", "SLUT"
}

def format_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h:01d}:{m:02d}:{s:02d}.{cs:02d}"

print("Loading Whisper model for transcription...")
model = WhisperModel("base.en", device="cpu", compute_type="int8")

rendered_shorts = []

for idx, cfg in enumerate(CLIPS_CONFIG):
    short_num = idx + 1
    out_mp4 = OUTPUT_DIR / f"clean_court_short_{short_num:02d}.mp4"
    src_file = WORKDIR / "sources" / cfg["source"]
    
    print(f"\n========================================================")
    print(f"[{short_num:02d}/20] Producing: {cfg['title']}")
    print(f"Source: {cfg['source']} ({cfg['start']:.1f}s -> {cfg['end']:.1f}s)")
    print(f"========================================================")
    
    if not src_file.exists():
        print(f"ERROR: Source file not found: {src_file}")
        continue

    # Step 1: Probe dimensions
    cmd_probe = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'json', str(src_file)]
    res_probe = subprocess.run(cmd_probe, capture_output=True, text=True)
    probe_data = json.loads(res_probe.stdout)
    sw = int(probe_data['streams'][0]['width'])
    sh = int(probe_data['streams'][0]['height'])
    
    # Calculate crop & scale for vertical 1080x1920
    # 9:16 target aspect ratio
    target_ar = 9.0 / 16.0
    src_ar = float(sw) / float(sh)
    
    if abs(src_ar - target_ar) < 0.05:
        # Already vertical 9:16
        vf_crop = "scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"
    elif src_ar > target_ar:
        # Wider than 9:16 (e.g. 16:9, square, or 4:5): crop width centered
        crop_w = int(sh * 9 / 16)
        x_offset = int((sw - crop_w) * cfg["cx_ratio"])
        vf_crop = f"crop={crop_w}:{sh}:{x_offset}:0,scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"
    else:
        # Taller than 9:16: crop height
        crop_h = int(sw * 16 / 9)
        y_offset = int((sh - crop_h) / 2)
        vf_crop = f"crop={sw}:{crop_h}:0:{y_offset},scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"

    # Step 2: Slice and normalize audio + scale video
    temp_sliced = PARTS_DIR / f"temp_{cfg['id']}_rough.mp4"
    duration = cfg["end"] - cfg["start"]
    
    cmd_slice = [
        "ffmpeg", "-y",
        "-ss", f"{cfg['start']:.2f}",
        "-t", f"{duration:.2f}",
        "-i", str(src_file),
        "-vf", vf_crop,
        "-af", "loudnorm=I=-14:LRA=11:TP=-1.5",
        "-ar", "48000",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-avoid_negative_ts", "make_zero",
        str(temp_sliced)
    ]
    res_slice = subprocess.run(cmd_slice, capture_output=True, text=True)
    if res_slice.returncode != 0:
        print(f"FFmpeg slice error on {cfg['id']}: {res_slice.stderr[:100]}")
        continue

    # Step 3: Transcribe with Whisper for word-level timestamps
    segments_gen, _ = model.transcribe(str(temp_sliced), word_timestamps=True, vad_filter=True)
    words_list = []
    
    for s in segments_gen:
        if s.words:
            for w in s.words:
                clean_word = w.word.strip().upper()
                clean_word = "".join(ch for ch in clean_word if ch.isalnum() or ch in ["'", "-"])
                if clean_word:
                    # Enforce strict PG blacklist: censor any 13+ words
                    if clean_word in BLACKLIST_WORDS:
                        clean_word = "[BEEP]"
                    words_list.append({
                        "word": clean_word,
                        "start": w.start,
                        "end": w.end
                    })

    # Step 4: Generate 1-word pop-in ASS file
    ass_path = PARTS_DIR / f"{cfg['id']}.ass"
    ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CourtPop,Arial Black,92,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,0,2,40,40,850,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for i, w in enumerate(words_list):
        w_start = w["start"]
        if i + 1 < len(words_list):
            next_start = words_list[i+1]["start"]
            w_end = min(max(w["end"], w_start + 0.15), next_start)
        else:
            w_end = max(w["end"], w_start + 0.25)
        
        t_start = format_ass_time(w_start)
        t_end = format_ass_time(w_end)
        ass_content += f"Dialogue: 0,{t_start},{t_end},CourtPop,,0,0,0,,{w['word']}\n"

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    # Step 5: Burn ASS captions
    escaped_ass = str(ass_path).replace("\\", "/").replace(":", "\\:")
    cmd_burn = [
        "ffmpeg", "-y",
        "-i", str(temp_sliced),
        "-vf", f"ass='{escaped_ass}'",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(out_mp4)
    ]
    res_burn = subprocess.run(cmd_burn, capture_output=True, text=True)
    if res_burn.returncode == 0:
        size_mb = os.path.getsize(out_mp4) / 1e6
        print(f"✓ Short #{short_num:02d} rendered: {out_mp4.name} ({size_mb:.1f} MB, {duration:.1f}s, {len(words_list)} words)")
        rendered_shorts.append({
            "num": short_num,
            "title": cfg["title"],
            "description": cfg["description"],
            "path": str(out_mp4),
            "duration": duration
        })
    else:
        print(f"FFmpeg subtitle burn failed on {cfg['id']}: {res_burn.stderr[:100]}")

    # Cleanup temp sliced
    try:
        os.remove(temp_sliced)
    except Exception:
        pass

print(f"\n========================================================")
print(f"BATCH PRODUCTION COMPLETE: {len(rendered_shorts)} / 20 SHORTS READY!")
print(f"========================================================")

# Step 6: Register in SQLite database (factory.db)
conn = sqlite3.connect(ROOT / "factory.db")
c = conn.cursor()

# Ensure source exists for Court Unfiltered
c.execute("SELECT id FROM sources WHERE channel = 'Court Unfiltered Daily'")
src_row = c.fetchone()
if src_row:
    court_source_id = src_row[0]
else:
    c.execute("""
        INSERT INTO sources (channel, ytid, title, url, discovered_at, status)
        VALUES ('Court Unfiltered Daily', 'court_unfiltered_fb', 'Court Unfiltered Civil Disputes', 'https://facebook.com/caughtinprovidence', datetime('now'), 'processed')
    """)
    court_source_id = c.lastrowid

registered_clip_ids = []
for rs in rendered_shorts:
    c.execute("""
        INSERT INTO clips (
            source_id, start, end, title, reason, score, caption, hashtags, 
            status, rendered_path, created_at, kind
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        court_source_id,
        0.0,
        rs["duration"],
        rs["title"],
        "Clean PG Civil Courtroom Dramatic Moment (Zero 13+)",
        95.0,
        rs["description"],
        '["#shorts", "#courtroom", "#viral", "#judgecaprio", "#judgemathis"]',
        'edited',
        rs["path"],
        datetime.now().isoformat(),
        'courtroom'
    ))
    clip_id = c.lastrowid
    registered_clip_ids.append(clip_id)
    rs["clip_id"] = clip_id

conn.commit()
conn.close()
print(f"Registered {len(registered_clip_ids)} courtroom shorts into factory.db (Clip IDs: {registered_clip_ids})")

# Step 7: Update schedule_manifest.json with the new Courtroom clip_ids
manifest_path = ROOT / "schedule_manifest.json"
if manifest_path.exists():
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    court_idx = 0
    updated_slots = 0
    for entry in manifest:
        if entry.get("day_type") == "Courtroom" and entry.get("clip_id") is None:
            if court_idx < len(rendered_shorts):
                short_info = rendered_shorts[court_idx]
                entry["clip_id"] = short_info["clip_id"]
                entry["title"] = short_info["title"]
                entry["file"] = short_info["path"]
                court_idx += 1
                updated_slots += 1

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"Updated {updated_slots} reserved Courtroom schedule slots in schedule_manifest.json!")

with open(WORKDIR / "rendered_manifest.json", "w", encoding="utf-8") as f:
    json.dump(rendered_shorts, f, indent=2)
