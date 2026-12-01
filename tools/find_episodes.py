import yt_dlp

def search_podcasts(query, count=4):
    ydl = yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True})
    res = ydl.extract_info(f"ytsearch{count}:{query}", download=False)
    results = []
    for e in res.get('entries', []):
        results.append({
            'id': e['id'],
            'title': e['title'],
            'url': f"https://www.youtube.com/watch?v={e['id']}",
            'duration': e.get('duration')
        })
    return results

if __name__ == "__main__":
    print("--- Raj Shamani FO ---")
    for r in search_podcasts("Raj Shamani Figuring Out podcast", 4):
        print(r['id'], "|", r['title'])
    
    print("\n--- TRS Hindi ---")
    for r in search_podcasts("Ranveer Allahbadia TRS Hindi podcast", 4):
        print(r['id'], "|", r['title'])

    print("\n--- JRE Tech / Science ---")
    for r in search_podcasts("Joe Rogan Experience science podcast", 4):
        print(r['id'], "|", r['title'])
