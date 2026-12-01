import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db
from factory.agents import uploader

ist = timezone(timedelta(hours=5, minutes=30))
slot = datetime(2026, 11, 27, 18, 0, tzinfo=ist)

clip = dict(db.clip_by_id(124))
print(f"Attempting upload of clip {clip['id']}: {clip['title']}")
print(f"Target publishAt: {slot.isoformat()}")

try:
    res = uploader.upload_youtube(clip, publish_at=slot)
    print("SUCCESS! Uploaded to YouTube:", res)
    db.record_upload(clip['id'], 'youtube', res['external_id'], res['url'])
    db.set_clip_status(clip['id'], 'uploaded')
    print("Recorded in database as uploaded!")
except Exception as e:
    print("YouTube API Exception:", type(e), e)
