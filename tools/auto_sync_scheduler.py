"""Automated Synchronizer Daemon for YouTube Scheduled Uploads.
Continuously syncs clips from schedule_manifest.json to YouTube server-side schedule.
When YouTube's rolling 24-hour upload quota resets, it automatically uploads each
clip to its reserved slot without requiring manual intervention.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rich.console import Console
from factory import db, notify
from factory.agents import uploader

console = Console()

def sync_batch():
    manifest_file = ROOT / "schedule_manifest.json"
    if not manifest_file.exists():
        console.print("[yellow]schedule_manifest.json not found.[/]")
        return False

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    
    with db.conn() as c:
        uploaded_ids = {r[0] for r in c.execute("SELECT id FROM clips WHERE status='uploaded'").fetchall()}

    pending = [item for item in manifest if item.get("clip_id") and item["clip_id"] not in uploaded_ids]
    if not pending:
        console.print("[bold green]All manifest clips have been successfully scheduled on YouTube![/]")
        return True

    console.print(f"[cyan]Attempting upload sync for {len(pending)} pending scheduled clips...[/]")

    for item in pending:
        clip_id = item["clip_id"]
        clip = db.clip_by_id(clip_id)
        if not clip:
            continue
        clip_dict = dict(clip)

        slot_dt = datetime.fromisoformat(item["slot_iso"])
        console.print(f"Uploading clip #{clip_id} ({item['language']}) for {item['slot']}...")

        try:
            res = uploader.upload_youtube(clip_dict, publish_at=slot_dt)
            if res and (res.get("external_id") or res.get("id")):
                ext_id = res.get("external_id") or res.get("id")
                db.record_upload(clip_id, "youtube", ext_id, res["url"])
                db.set_clip_status(clip_id, "uploaded")
                console.print(f"  [bold green]✓ LIVE ON YOUTUBE:[/] {res['url']} -> {item['slot']}")
                notify.notify("Short Scheduled", item["title"], res["url"])
        except Exception as ex:
            err = str(ex).lower()
            if "uploadlimitexceeded" in err or "quota" in err or "400" in err or "403" in err:
                console.print(f"[bold yellow]YouTube 24h upload limit still active. Will retry in 30 minutes.[/]")
                return False
            else:
                console.print(f"[red]Error uploading clip {clip_id}: {ex}[/]")

    return False

def main():
    console.rule("[bold cyan]YouTube Auto-Sync Daemon Started[/]")
    while True:
        done = sync_batch()
        if done:
            break
        console.print("[dim]Sleeping for 30 minutes before next quota check...[/]\n")
        time.sleep(1800)

if __name__ == "__main__":
    main()
