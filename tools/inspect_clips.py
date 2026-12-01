import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db

with db.conn() as c:
    row = c.execute("SELECT transcript_json FROM sources WHERE id=7").fetchone()

t = json.loads(row["transcript_json"])

print("--- SEGMENTS 430s - 475s (Clip 28) ---")
for s in t:
    if 430 <= s["start"] <= 475:
        print(f"[{s['start']:.1f} - {s['end']:.1f}] {s['text']}")

print("\n--- SEGMENTS 325s - 365s (Clip 29) ---")
for s in t:
    if 325 <= s["start"] <= 365:
        print(f"[{s['start']:.1f} - {s['end']:.1f}] {s['text']}")
