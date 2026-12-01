import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from factory import db, notify
from factory.agents import editor, finishing_editor, uploader
from factory.utils import hinglish, safety

console = Console()

def run_post_hindi():
    console.rule("[bold cyan]Step 1: Check Candidates from TRS Hindi Episode[/]")
    cands = db.clips_by_status("candidate")
    if not cands:
        console.print("[yellow]No candidates found in database yet. Waiting for Finder to finish scoring...[/]")
        return False

    console.print(f"[green]Found {len(cands)} candidate clips![/]")
    for c in cands[:3]:
        console.print(f"  • ID {c['id']}: [bold]{c['title']}[/] (Score: {c['score']}) [{c['start']:.1f}s - {c['end']:.1f}s]")

    # Select the #1 best candidate
    best = cands[0]
    clip_id = best["id"]
    console.print(f"\n[bold green]Selected Top Candidate:[/] ID {clip_id} - [cyan]{best['title']}[/]")
    
    # Mark it approved and reject the others for now so editor focuses on this clip
    db.set_clip_status(clip_id, "approved")
    for other in cands[1:]:
        db.set_clip_status(other["id"], "candidate")

    console.rule(f"[bold cyan]Step 2: Rendering Clip {clip_id} to Vertical Short[/]")
    editor.edit_all()

    fresh = db.clip_by_id(clip_id)
    if fresh["status"] != "edited":
        console.print(f"[red]Error: Clip {clip_id} failed to render. Status: {fresh['status']}[/]")
        return False

    console.rule(f"[bold cyan]Step 3: QA Review on Clip {clip_id}[/]")
    finishing_editor.finish_all(clip_ids=[clip_id])

    console.rule(f"[bold cyan]Step 4: Posting LIVE to YouTube Now[/]")
    try:
        res = uploader.upload_youtube(fresh, publish_at=None)
        if res:
            db.record_upload(clip_id, "youtube", res["external_id"], res["url"])
            db.set_clip_status(clip_id, "uploaded")
            console.print(f"\n[bold green]🎉 SUCCESS! LIVE YouTube Short posted:[/] {res['url']}")
            notify.notify("Hindi Short LIVE", fresh["title"], res["url"])
            return True
    except Exception as ex:
        console.print(f"\n[red]Upload encounter: {ex}[/]")
        # Export for scheduler backup if YouTube quota is active
        r = uploader.export_for_scheduler(fresh, "youtube")
        console.print(f"[yellow]Exported rendered short to: {r.get('url')}[/]")
        return False

if __name__ == "__main__":
    run_post_hindi()
