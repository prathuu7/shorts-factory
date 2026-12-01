from ddgs import DDGS
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

queries = [
    'facebook video "Caught in Providence" funny',
    'facebook video "Caught in Providence" parking ticket',
    'facebook video "Caught in Providence" hilarious',
    'facebook video "Caught in Providence" speeding',
    'facebook video "Judge Mathis" neighbor dispute',
    'facebook video "Judge Mathis" hilarious',
    'facebook video "Judge Mathis" crazy prank',
    'facebook video "Judge Judy" hilarious dog',
    'facebook video "Judge Judy" funny moment',
    'facebook video "Judge Judy" neighbor car',
    'facebook video "Divorce Court" hilarious judge'
]

results = []
seen = set()

with DDGS() as ddgs:
    for q in queries:
        try:
            for r in ddgs.text(q, max_results=10):
                href = r.get('href', '')
                title = r.get('title', '')
                if 'facebook.com' in href and ('/videos/' in href or '/watch/' in href or '/reel/' in href):
                    clean_url = href.split('?')[0]
                    # Make sure it's an actual video page with digits in URL
                    if clean_url not in seen and any(char.isdigit() for char in clean_url):
                        t_lower = title.lower()
                        # Strict PG filter: NO sexual words, NO paternity, NO cheating
                        if not any(k in t_lower for k in [
                            "paternity", "dna", "affair", "cheating", "baby mama", 
                            "intimate", "sex", "naked", "bedroom", "slept with", "side piece"
                        ]):
                            seen.add(clean_url)
                            results.append({"title": title, "url": clean_url})
                            print(f"[{len(results):02d}] {title[:60]} -> {clean_url}")
        except Exception as e:
            print(f"Error on {q}: {e}")

print(f"\nIndexed {len(results)} clean courtroom videos.")
with open("workdir/courtroom/clean_fb_sources.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)
