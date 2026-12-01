import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.produce_next_42_shorts import extract_candidates_for_source, TARGET_SOURCES

src = TARGET_SOURCES[0]
cands = extract_candidates_for_source(13, src, [], 6)
print(f"Extracted {len(cands)} candidates for {src['ytid']}:")
for idx, c in enumerate(cands, 1):
    print(f"[{idx}] {c['start']}-{c['end']}s ({(c['end']-c['start']):.1f}s): {c['title']}")
    print(f"     Caption: {c['caption'][:90]}...")
