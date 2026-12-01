import json

data = json.load(open(r'c:\Users\PRATHAM\OneDrive\Desktop\shorts factory\workdir\interrogations\ae_room.transcript.json', encoding='utf-8'))
for s in data:
    for w in s.get('words', []):
        if 151.0 <= w['start'] <= 180.0:
            print(f"{w['start']} - {w['end']}: {w['word']}")
