import sys
from pathlib import Path
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from googleapiclient.discovery import build
from factory import db, notify
from factory.agents.uploader import _youtube_credentials

console = Console()

def remove_all_scheduled():
    console.rule("[bold red]Removing All Scheduled Videos from YouTube & Database[/]")
    
    # 1. Connect to YouTube
    creds = _youtube_credentials()
    yt = build("youtube", "v3", credentials=creds)
    
    # 2. Find all uploaded videos on the channel
    console.print("[dim]Fetching channel videos from YouTube...[/]")
    r = yt.search().list(part="id", forMine=True, type="video", maxResults=50).execute()
    ids = [i["id"]["videoId"] for i in r.get("items", [])]
    if not ids:
        console.print("[yellow]No videos found on YouTube channel.[/]")
        return
        
    v = yt.videos().list(part="snippet,status", id=",".join(ids)).execute()
    now = datetime.now(timezone.utc)
    
    scheduled_to_delete = []
    live_videos = []
    
    for it in v.get("items", []):
        vid_id = it["id"]
        title = it["snippet"]["title"]
        status = it["status"]
        privacy = status.get("privacyStatus")
        publish_at = status.get("publishAt")
        
        # A video is scheduled if it is private with a publishAt timestamp in the future
        if privacy == "private" and publish_at:
            dt = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
            if dt > now:
                scheduled_to_delete.append((vid_id, title, publish_at))
                continue
        live_videos.append((vid_id, title, privacy))
        
    console.print(f"[bold]Found {len(scheduled_to_delete)} scheduled video(s) on YouTube to remove.[/]")
    
    # 3. Delete each scheduled video from YouTube
    deleted_ids = []
    for vid_id, title, pub in scheduled_to_delete:
        try:
            yt.videos().delete(id=vid_id).execute()
            deleted_ids.append(vid_id)
            console.print(f"  [green]✓ Deleted from YouTube:[/] {vid_id} - [dim]{title}[/] (was scheduled for {pub})")
        except Exception as ex:
            console.print(f"  [red]Failed to delete {vid_id}:[/] {ex}")
            
    # 4. Clean up factory.db uploads and clips
    with db.conn() as c:
        for vid_id in deleted_ids:
            # find clip_id
            row = c.execute("SELECT clip_id FROM uploads WHERE external_id=?", (vid_id,)).fetchone()
            if row:
                clip_id = row["clip_id"]
                c.execute("DELETE FROM uploads WHERE external_id=?", (vid_id,))
                c.execute("UPDATE clips SET status='rejected' WHERE id=?", (clip_id,))
                console.print(f"  [dim]Cleaned DB for clip {clip_id} (marked rejected)[/]")
                
        # Also clean up any unposted 'edited' queue clips so nothing is pending
        edited_rows = c.execute("SELECT id, title FROM clips WHERE status='edited'").fetchall()
        for r in edited_rows:
            c.execute("UPDATE clips SET status='rejected' WHERE id=?", (r["id"],))
            console.print(f"  [dim]Reset pending queue clip {r['id']} ('{r['title']}') to rejected[/]")

    # 5. Summary
    console.rule("[bold green]Scheduled Videos Removed Successfully[/]")
    console.print(f"[bold green]Deleted {len(deleted_ids)} scheduled videos from YouTube.[/]")
    console.print("\n[bold cyan]Remaining Live / Public Videos on YouTube Channel:[/]")
    for vid_id, title, priv in live_videos:
        console.print(f"  • [green]{priv.upper()}[/]: https://youtube.com/shorts/{vid_id} - {title}")
        
    notify.notify("Scheduled Videos Removed", f"Deleted {len(deleted_ids)} scheduled videos from YouTube.")

if __name__ == "__main__":
    remove_all_scheduled()
