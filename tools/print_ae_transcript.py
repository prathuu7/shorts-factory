import json

data = json.load(open('workdir/interrogations/ae_interrogation.transcript.json', encoding='utf-8'))
for i, s in enumerate(data):
    print(f"[{i}] {s['start']}s -> {s['end']}s: {s['text']}")
