import subprocess
import json
import os

urls = [
    ("511076405432583", "Always watch video tape", "https://www.facebook.com/caughtinprovidence/videos/511076405432583/"),
    ("1935166453720254", "Shocking confession speeding", "https://www.facebook.com/caughtinprovidence/videos/1935166453720254/"),
    ("1145866084454620", "Cute and funny Caprio", "https://www.facebook.com/caughtinprovidence/videos/1145866084454620/"),
    ("677114916951486", "Judge Mathis comedian", "https://www.facebook.com/hilariousomarr/videos/677114916951486/"),
    ("1686692165469666", "Judge Mathis hilarious", "https://www.facebook.com/lutrina.mcarthur/videos/1686692165469666/"),
    ("1467661044324767", "Johnny Depp divorce court", "https://www.facebook.com/BoxofficeMovieScenes/videos/1467661044324767/"),
    ("1007436495744072", "Hilarious divorce court case", "https://www.facebook.com/isaacdavidshekwolo/videos/1007436495744072/"),
    ("1828483928130681", "Divorce judge moments", "https://www.facebook.com/crimecourt5/videos/1828483928130681/"),
    ("1552614889183071", "Officer sounds prank", "https://www.facebook.com/caughtinprovidence/videos/1552614889183071/")
]

valid = []
for vid_id, name, url in urls:
    cmd = [".venv/Scripts/python", "-m", "yt_dlp", "--skip-download", "--print", "%(id)s|||%(title)s|||%(duration)s", url]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and "|||" in res.stdout:
        parts = res.stdout.strip().split("|||")
        dur = float(parts[2]) if len(parts) > 2 and parts[2] != 'NA' else 0
        valid.append({"id": vid_id, "name": name, "url": url, "duration": dur, "title": parts[1]})
        print(f"SUCCESS: [{vid_id}] {name} ({dur}s)")
    else:
        print(f"FAIL: [{vid_id}] {name} - {res.stderr[:80]}")

print(f"\nTotal downloadable: {len(valid)} / {len(urls)}")
with open("workdir/courtroom/tested_fb_videos.json", "w", encoding="utf-8") as f:
    json.dump(valid, f, indent=2)
