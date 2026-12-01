import subprocess
import os
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

os.makedirs("workdir/courtroom/sources", exist_ok=True)

with open("workdir/courtroom/tested_fb_videos.json", "r", encoding="utf-8") as f:
    videos = json.load(f)

print(f"Starting direct download of {len(videos)} clean PG courtroom sources...")

downloaded = []
for i, v in enumerate(videos):
    vid_id = v["id"]
    name = v["name"].replace(" ", "_")
    out_tmpl = f"workdir/courtroom/sources/{vid_id}_{name}.%(ext)s"
    
    # Check if already downloaded
    existing = [f for f in os.listdir("workdir/courtroom/sources") if f.startswith(f"{vid_id}_") and f.endswith(".mp4")]
    if existing:
        full_path = os.path.join("workdir/courtroom/sources", existing[0])
        print(f"[{i+1}/{len(videos)}] ALREADY EXISTS: {existing[0]} ({os.path.getsize(full_path)/1e6:.1f}MB)")
        downloaded.append({"id": vid_id, "name": v["name"], "path": full_path, "duration": v["duration"]})
        continue

    print(f"\n[{i+1}/{len(videos)}] Downloading {v['name']} ({v['duration']}s)...")
    cmd = [
        ".venv/Scripts/python", "-m", "yt_dlp",
        "-f", "best[ext=mp4]/best",
        "-o", out_tmpl,
        "--no-playlist",
        v["url"]
    ]
    
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        found = [f for f in os.listdir("workdir/courtroom/sources") if f.startswith(f"{vid_id}_") and f.endswith(".mp4")]
        if found:
            full_path = os.path.join("workdir/courtroom/sources", found[0])
            size_mb = os.path.getsize(full_path) / 1e6
            print(f"✓ SUCCESS: {found[0]} ({size_mb:.1f} MB)")
            downloaded.append({"id": vid_id, "name": v["name"], "path": full_path, "duration": v["duration"]})
        else:
            print(f"Downloaded but mp4 not found in folder: {res.stdout[:100]}")
    else:
        print(f"Error downloading {vid_id}: {res.stderr[:100]}")

print(f"\nDownloaded {len(downloaded)} / {len(videos)} sources successfully!")
with open("workdir/courtroom/downloaded_sources.json", "w", encoding="utf-8") as f:
    json.dump(downloaded, f, indent=2)
