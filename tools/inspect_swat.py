import json

swat = json.load(open('workdir/interrogations/swat_raid.transcript.json', encoding='utf-8'))
for i, s in enumerate(swat):
    print(f"[{i}] {s['start']}s -> {s['end']}s: {s['text']}")
