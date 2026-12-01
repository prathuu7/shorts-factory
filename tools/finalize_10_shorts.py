import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from factory import db
from factory.agents import editor, finishing_editor, uploader

console = Console()

def main():
    console.rule("[bold cyan]Step 1: Preparing Final 3 Clean Shorts")
    
    # 1. Clip 7 is already rendered and ready
    c7_path = ROOT_DIR / "output" / "clip_7.mp4"
    if c7_path.exists():
        db.set_clip_status(7, "edited", rendered_path=str(c7_path))
        console.print(f"[green]✓ Clip 7 marked ready:[/] {c7_path}")
    
    # 2. Get source IDs for Perlmutter and Lacovara
    with db.conn() as c:
        src_perlmutter = c.execute("SELECT id FROM sources WHERE url LIKE '%FRoQOzZRcpw%'").fetchone()[0]
        src_lacovara = c.execute("SELECT id FROM sources WHERE url LIKE '%jv92XSW5NQE%'").fetchone()[0]

    # 3. Add Clip 17 (Dinosaur Reconstruction Mystery) with tighter bounds (59s)
    c17_id = db.add_clip(
        source_id=src_lacovara,
        start=1353.3,
        end=1412.5,
        title="Why Every Dinosaur Reconstruction Is Probably Wrong",
        reason="Visual curiosity hook comparing hippo skeletons to dinosaurs, completely clean science discussion.",
        score=92.0,
        caption="Did you know dinosaur reconstructions might look completely different than reality? #dinosaurs #science #podcast #jre #shorts",
        hashtags=["#dinosaurs", "#science", "#podcast", "#shorts"]
    )
    db.set_clip_status(c17_id, "approved")
    console.print(f"[green]✓ Created & approved Clip {c17_id}[/]")

    # 4. Add Clip 18 (Architect of Brain Destiny)
    c18_id = db.add_clip(
        source_id=src_perlmutter,
        start=761.7,
        end=797.7,
        title="You Are the Architect of Your Brain's Destiny",
        reason="Powerful brain doctor quote on taking agency of your health before it's too late.",
        score=95.0,
        caption="The time to fix the roof is when the sun is shining. Take control of your brain health today. #brainhealth #mindset #dementia #podcast #shorts",
        hashtags=["#brainhealth", "#mindset", "#health", "#shorts"]
    )
    db.set_clip_status(c18_id, "approved")
    console.print(f"[green]✓ Created & approved Clip {c18_id}[/]")

    console.rule("[bold cyan]Step 2: Rendering Clips 17 & 18")
    editor.edit_all()

    console.rule("[bold cyan]Step 3: Finishing Review QA")
    finishing_editor.finish_all()
    finishing_editor.ensure_floor(min_queue=1)

    console.rule("[bold cyan]Step 4: Scheduling Remaining Clips to Complete 10 Videos")
    scheduled = uploader.schedule_day(assume_yes=True)
    console.print(f"\n[bold green]✓ Successfully scheduled {scheduled} new clips![/]")

if __name__ == "__main__":
    main()
