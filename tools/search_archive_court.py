import urllib.request
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

query = 'title:("Judge Mathis" OR "Caught In Providence" OR "Divorce Court" OR "Judge Judy") AND mediatype:video'
url = f'https://archive.org/advancedsearch.php?q={urllib.parse.quote(query)}&fl[]=identifier,title,description,downloads&sort[]=downloads+desc&rows=30&page=1&output=json'

req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode('utf-8'))
        docs = data['response']['docs']
        print(f"Found {len(docs)} courtroom items on Archive.org:")
        for d in docs:
            title = d.get('title', '')
            ident = d.get('identifier', '')
            print(f"- [{ident}] {title}")
except Exception as e:
    print(f"Error querying archive.org: {e}")
