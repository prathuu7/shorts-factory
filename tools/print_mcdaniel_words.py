import json

data = json.load(open(r'c:\Users\PRATHAM\OneDrive\Desktop\shorts factory\workdir\interrogations\mcdaniel.transcript.json', encoding='utf-8'))
for s in data:
    for w in s.get('words', []):
        if 125.0 <= w['start'] <= 156.0:
            print(f"{w['start']} - {w['end']}: {w['word']}")
