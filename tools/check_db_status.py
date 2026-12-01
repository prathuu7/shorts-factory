import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from factory import db

with db.conn() as c:
    total = c.execute("SELECT COUNT(id) FROM clips").fetchone()[0]
    uploaded = c.execute("SELECT COUNT(id) FROM clips WHERE status='uploaded'").fetchone()[0]
    edited = c.execute("SELECT COUNT(id) FROM clips WHERE status='edited'").fetchone()[0]
    print(f"Total clips: {total}")
    print(f"Uploaded: {uploaded}")
    print(f"Edited (Ready to post): {edited}")
    
    # Check pending clips by language
    hindi_clips = c.execute("""
        SELECT c.id, c.title, s.channel 
        FROM clips c JOIN sources s ON c.source_id = s.id 
        WHERE c.status='edited' AND (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%')
    """).fetchall()
    
    english_clips = c.execute("""
        SELECT c.id, c.title, s.channel 
        FROM clips c JOIN sources s ON c.source_id = s.id 
        WHERE c.status='edited' AND (s.channel LIKE '%rogan%' OR s.channel LIKE '%ceo%')
    """).fetchall()

    print(f"Pending Hindi podcast clips: {len(hindi_clips)}")
    print(f"Pending English podcast clips: {len(english_clips)}")
