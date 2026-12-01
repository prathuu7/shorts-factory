from ddgs import DDGS
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

searches = [
    "site:facebook.com/caughtinprovidence/videos",
    "site:facebook.com/JudgeMathisTV/videos",
    "site:facebook.com/DivorceCourt/videos funny dispute",
    "site:facebook.com/CaughtInProvidence funny case"
]

all_videos = []
seen = set()

with DDGS() as ddgs:
    for q in searches:
        try:
            print(f"Searching: {q}...")
            res = ddgs.text(q, max_results=15)
            for r in res:
                url = r.get('href', '')
                title = r.get('title', '')
                if '/videos/' in url or '/watch/' in url:
                    # Clean URL
                    clean_url = url.split('?')[0]
                    if clean_url not in seen:
                        # Filter out any 13+ keywords
                        t_lower = title.lower()
                        if not any(k in t_lower for k in ["paternity", "dna", "affair", "cheating", "baby mama", "intimate", "sex"]):
                            seen.add(clean_url)
                            all_videos.append({"title": title, "url": clean_url})
                            print(f"  + [Clean PG] {title[:60]} -> {clean_url}")
        except Exception as e:
            print(f"Error on {q}: {e}")

print(f"\nTotal clean PG courtroom videos indexed: {len(all_videos)}")
with open("workdir/courtroom/clean_fb_sources.json", "w", encoding="utf-8") as f:
    json.dump(all_videos, f, indent=2)
