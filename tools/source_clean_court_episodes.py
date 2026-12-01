import subprocess
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

# Search queries for clean, hilarious, non-sexual courtroom cases
# (pranks, property damage, bizarre disputes, petty revenge)
queries = [
    "Judge Mathis crazy prank case full episode",
    "Judge Mathis hilarious neighbor dispute full episode",
    "America Court with Judge Ross funny dispute",
    "Caught in Providence funniest cases Judge Caprio",
    "Divorce court wedding dress destruction"
]

results = []
print("Searching for clean PG courtroom cases (ZERO 13+ / sexual content)...")

for q in queries:
    cmd = [
        ".venv/Scripts/python", "-m", "yt_dlp",
        f"ytsearch3:{q}",
        "--flat-playlist",
        "--print", "%(id)s|||%(title)s|||%(duration)s|||%(view_count)s"
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        for line in res.stdout.strip().split("\n"):
            if "|||" in line:
                parts = line.split("|||")
                if len(parts) >= 2:
                    vid_id, title = parts[0].strip(), parts[1].strip()
                    # Filter out any keywords with 13+ themes
                    title_lower = title.lower()
                    if not any(k in title_lower for k in ["paternity", "dna", "affair", "cheating", "baby mama", "intimate", "sex"]):
                        results.append({"id": vid_id, "title": title})
                        print(f"  [PG Clean] {vid_id}: {title}")
    except Exception as e:
        print(f"Error searching {q}: {e}")

with open("workdir/courtroom/clean_episodes.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print(f"\nIndexed {len(results)} clean courtroom episodes ready for production.")
