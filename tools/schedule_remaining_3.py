import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from factory import db
from factory.agents import finder, editor, finishing_editor, uploader

console = Console()
URL = "https://www.youtube.com/watch?v=dMBBOawFy_4"  # JRE #2578 - Calley Means (Clean Health & Food Reform)

def main():
    console.rule("[bold cyan]Finding Clean Candidates from Calley Means Episode")
    finder.find(URL)

    # Approve up to 3 best candidates
    cands = db.clips_by_status("candidate")
    console.print(f"Found {len(cands)} candidates.")
    to_approve = min(len(cands), 3)
    for c in cands[:to_approve]:
        db.set_clip_status(c["id"], "approved")
        console.print(f"  [green]✓ Approved clip {c['id']}:[/] {c['title']} ({c['end'] - c['start']:.0f}s)")

    for c in cands[to_approve:]:
        db.set_clip_status(c["id"], "rejected")

    console.rule("[bold cyan]Rendering Approved Clips")
    editor.edit_all()

    console.rule("[bold cyan]Finishing Review")
    finishing_editor.finish_all()
    finishing_editor.ensure_floor(min_queue=1)

    console.rule("[bold cyan]Scheduling to YouTube (12:00 PM & 6:00 PM IST Slots)")
    scheduled = uploader.schedule_day(assume_yes=True)
    console.print(f"\n[green]✓ Successfully scheduled {scheduled} more clip(s) to complete 10 videos![/]")

if __name__ == "__main__":
    main()
