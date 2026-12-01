"""Count available clean non-overlapping candidate clips in existing transcripts.
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory.utils import safety, hinglish

conn = sqlite3.connect(ROOT / "factory.db")
c = conn.cursor()
existing_clips = c.execute("SELECT source_id, start, end FROM clips").fetchall()
conn.close()

sources_to_check = [
    (5, "M4EJfL83BVw", "Hindi - TRS Vinay Shah"),
    (7, "ktKhpQz1jNI", "Hindi - TRS Mythpat"),
    (2, "FRoQOzZRcpw", "English - DOAC Dr. Perlmutter"),
    (4, "dMBBOawFy_4", "English - JRE Calley Means"),
    (6, "aUIfO-vZ_W8", "English - JRE Greg Anderson"),
    (3, "jv92XSW5NQE", "English - JRE Kenneth Lacovara"),
    (1, "cvqaIVwnDPE", "English - JRE MMA Tommy McMillen"),
    (8, "ZHjNWVhHdJ8", "English - JRE Bob Gymlan"),
]

def overlaps(src_id, start, end, existing, selected, buffer=3.0):
    for s_id, s_start, s_end in existing:
        if s_id == src_id and not (end + buffer < s_start or start - buffer > s_end):
            return True
    for s in selected:
        s_id, s_start, s_end = s[0], s[1], s[2]
        if s_id == src_id and not (end + buffer < s_start or start - buffer > s_end):
            return True
    return False

all_selected = []

for src_id, ytid, desc in sources_to_check:
    tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
    if not tpath.exists():
        continue
    transcript = json.load(open(tpath, encoding="utf-8"))
    is_hindi = "Hindi" in desc
    
    # slide through segments to form 25s - 45s clips
    n_found = 0
    i = 0
    while i < len(transcript):
        start_s = transcript[i]["start"]
        # find end_s around 25s - 45s
        j = i
        while j < len(transcript) and (transcript[j]["end"] - start_s) < 26.0:
            j += 1
        if j >= len(transcript):
            break
        end_s = transcript[j]["end"]
        dur = end_s - start_s
        if 22.0 <= dur <= 52.0:
            if not overlaps(src_id, start_s, end_s, existing_clips, all_selected):
                # check safety
                text_slice = " ".join(s["text"] for s in transcript[i:j+1])
                is_clean, issue = safety.check_text(text_slice)
                if is_clean:
                    all_selected.append((src_id, start_s, end_s, text_slice))
                    n_found += 1
                    i = j + 1
                    continue
        i += 1
    print(f"[{desc}]: found {n_found} clean non-overlapping clips")

print(f"\nTotal clean clips found across all existing transcripts: {len(all_selected)}")
