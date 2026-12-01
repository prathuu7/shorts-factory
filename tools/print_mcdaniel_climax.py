import json

data = json.load(open('workdir/interrogations/mcdaniel.transcript.json', encoding='utf-8'))
for s in data:
    if 120.0 <= s['start'] <= 160.0:
        print(f"{s['start']}s -> {s['end']}s: {s['text']}")
