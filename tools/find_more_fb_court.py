from ddgs import DDGS
import json
import time
import sys

sys.stdout.reconfigure(encoding="utf-8")

queries = [
    'facebook video "Caught In Providence" kid',
    'facebook video "Caught In Providence" dog',
    'facebook video "Caught In Providence" ticket dismissed',
    'facebook video "Caught in Providence" funny moment',
    'facebook video "Judge Mathis" prank',
    'facebook video "Judge Mathis" car accident',
    'facebook video "Judge Judy" hilarious case',
    'facebook video "Judge Judy" dog',
    'facebook video "Judge Ross" dispute'
]

results = []
seen = {
    "511076405432583", "1935166453720254", "1145866084454620",
    "677114916951486", "1686692165469666", "1467661044324767",
    "1007436495744072", "1828483928130681", "1552614889183071"
}

with DDGS() as ddgs:
    for q in queries:
        try:
            print(f"Searching: {q}")
            for r in ddgs.text(q, max_results=8):
                href = r.get('href', '')
                title = r.get('title', '')
                if 'facebook.com' in href and ('/videos/' in href or '/watch/' in href or '/reel/' in href):
                    clean_url = href.split('?')[0]
                    # Extract ID from URL
                    parts = [p for p in clean_url.rstrip('/').split('/') if p.isdigit()]
                    if parts:
                        vid_id = parts[-1]
                        if vid_id not in seen:
                            t_lower = title.lower()
                            # Strict PG / Zero 13+ blacklist
                            if not any(k in t_lower for k in [
                                "paternity", "dna", "affair", "cheating", "baby mama",
                                "intimate", "sex", "naked", "bedroom", "slept with", "side piece", "adult"
                            ]):
                                seen.add(vid_id)
                                results.append({"id": vid_id, "title": title, "url": clean_url})
                                print(f"  + [{vid_id}] {title[:60]}")
            time.sleep(2)  # avoid rate-limiting
        except Exception as e:
            print(f"Error on {q}: {e}")
            time.sleep(3)

print(f"\nDiscovered {len(results)} additional clean candidates.")
with open("workdir/courtroom/additional_fb_sources.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)
