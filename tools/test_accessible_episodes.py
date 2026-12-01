import json
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

with open("workdir/courtroom/clean_episodes.json", "r", encoding="utf-8") as f:
    eps = json.load(f)

accessible = []
for ep in eps:
    vid_id = ep["id"]
    cmd = [".venv/Scripts/python", "-m", "yt_dlp", "--skip-download", "--print", "%(id)s", f"https://www.youtube.com/watch?v={vid_id}"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and vid_id in res.stdout:
        accessible.append(ep)
        print(f"Accessible: {vid_id} - {ep['title']}")
    else:
        print(f"Blocked: {vid_id}")

print(f"\nTotal accessible directly: {len(accessible)} / {len(eps)}")
with open("workdir/courtroom/accessible_episodes.json", "w", encoding="utf-8") as f:
    json.dump(accessible, f, indent=2)
