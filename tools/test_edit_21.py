import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db
from factory.agents import editor

with db.conn() as c:
    c.execute("UPDATE clips SET status='approved' WHERE id=21")

clip = db.clip_by_id(21)
print(f"Testing edit of clip 21: {clip['title']}")
t0 = time.time()
out = editor.edit_clip(clip)
print(f"Successfully edited clip 21 in {time.time() - t0:.1f}s to {out}")
