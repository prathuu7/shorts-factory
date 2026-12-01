import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

with open("workdir/courtroom/transcript_words.json", "r", encoding="utf-8") as f:
    data = json.load(f)

for i, s in enumerate(data["segments"]):
    print(f"[{i:02d}] {s['start']:06.2f} - {s['end']:06.2f}: {s['text']}")
