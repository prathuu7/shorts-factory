import urllib.request
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

subreddits = [
    "CourtTV",
    "PublicFreakout",
    "CaughtInProvidence",
    "JudgeJudy"
]

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)'}

for sub in subreddits:
    url = f"https://www.reddit.com/r/{sub}/search.json?q=courtroom&restrict_sr=1&sort=top&t=all&limit=10"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            posts = data.get('data', {}).get('children', [])
            print(f"\n--- Subreddit: r/{sub} ({len(posts)} posts) ---")
            for p in posts:
                pdata = p.get('data', {})
                title = pdata.get('title', '')
                is_video = pdata.get('is_video', False)
                url_post = pdata.get('url', '')
                if is_video:
                    print(f"  [VIDEO] {title} -> {url_post}")
                elif 'youtube' in url_post or 'youtu.be' in url_post:
                    print(f"  [YT] {title} -> {url_post}")
    except Exception as e:
        print(f"Error checking r/{sub}: {e}")
