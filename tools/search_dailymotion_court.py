import urllib.request
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

searches = [
    "judge mathis",
    "caught in providence",
    "judge judy funny",
    "divorce court funny"
]

for s in searches:
    url = f"https://api.dailymotion.com/videos?search={urllib.parse.quote(s)}&fields=id,title,duration,views_total,url&limit=10"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            items = data.get('list', [])
            print(f"\n--- Search: {s} ({len(items)} found) ---")
            for item in items:
                title = item.get('title', '')
                vid_id = item.get('id', '')
                dur = item.get('duration', 0)
                vurl = item.get('url', '')
                print(f"[{vid_id}] ({dur}s) {title} -> {vurl}")
    except Exception as e:
        print(f"Error querying {s}: {e}")
