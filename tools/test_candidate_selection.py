"""Test candidate moment selection across transcripts.
"""
import json
import sqlite3
from pathlib import Path
import re

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory.utils import safety, hinglish
from factory import db

conn = sqlite3.connect(ROOT / "factory.db")
c = conn.cursor()
existing_clips = c.execute("SELECT source_id, start, end FROM clips").fetchall()
conn.close()

print(f"Loaded {len(existing_clips)} existing clips to avoid overlap.")

def overlaps_existing(src_id, start, end, existing, buffer=5.0):
    for s_id, s_start, s_end in existing:
        if s_id == src_id:
            if not (end + buffer < s_start or start - buffer > s_end):
                return True
    return False

# Test source 5 (Vinay Shah)
t5 = json.load(open(ROOT / "workdir" / "M4EJfL83BVw.transcript.json", encoding="utf-8"))
print(f"Source 5 has {len(t5)} segments, duration: {t5[-1]['end']:.1f}s")
