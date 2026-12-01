import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db
from factory.agents import editor

with db.conn() as c:
    c.execute("UPDATE clips SET status='approved' WHERE id=10")

clip = db.clip_by_id(10)
print(f"Testing edit of clip {clip['id']}: {clip['title']}")
out = editor.edit_clip(clip)
print(f"Successfully edited clip {clip['id']} to {out}")
