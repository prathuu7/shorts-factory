import json

data = json.load(open('workdir/interrogations/mcdaniel.transcript.json', encoding='utf-8'))
for s in data:
    txt = s['text'].lower()
    if any(k in txt for k in ['body', 'found', 'torso', 'sit', 'think', 'police']):
        print(f"{s['start']}s -> {s['end']}s: {s['text']}")
