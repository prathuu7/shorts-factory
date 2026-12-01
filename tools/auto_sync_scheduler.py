"""Automated Synchronizer Daemon for YouTube Scheduled Uploads.
Continuously syncs clips from schedule_manifest.json to YouTube server-side schedule.
When YouTube's rolling 24-hour upload quota resets, it automatically uploads each
clip to its reserved slot without requiring manual intervention.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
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
from factory.config import resolve_media_path

console = Console()
IST = timezone(timedelta(hours=5, minutes=30))


def _next_open_slot(taken: set) -> datetime:
    slots = uploader._next_slots(1, ["12:00", "21:00"], taken=taken)
    if slots:
        return slots[0].astimezone(IST)
    return (datetime.now(IST) + timedelta(hours=24)).replace(hour=12, minute=0, second=0, microsecond=0)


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
    manifest_changed = False
    taken: set | None = None

    for item in pending:
        clip_id = item["clip_id"]
        clip = db.clip_by_id(clip_id)
        if not clip:
            continue
        clip_dict = dict(clip)

        media_path = resolve_media_path(clip_dict.get("rendered_path") or item.get("file") or "")
        if not media_path.exists():
            console.print(f"[yellow]Skipping clip #{clip_id}: file not found ({media_path})[/]")
            continue
        clip_dict["rendered_path"] = str(media_path)

        slot_dt = datetime.fromisoformat(item["slot_iso"])
        now_utc = datetime.now(timezone.utc)
        if slot_dt.astimezone(timezone.utc) <= now_utc + timedelta(minutes=15):
            if taken is None:
                try:
                    taken = uploader._taken_slots()
                except Exception:
                    taken = set()
            slot_dt = _next_open_slot(taken)
            taken.add(slot_dt)
            item["slot_iso"] = slot_dt.isoformat()
            item["slot"] = slot_dt.strftime("%Y-%m-%d %I:%M %p IST")
            manifest_changed = True
            console.print(f"[yellow]Bumped expired slot for clip #{clip_id} -> {item['slot']}[/]")

        console.print(f"Uploading clip #{clip_id} ({item.get('day_type', 'Clip')} - {item['language']}) for {item['slot']}...")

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
            if "uploadlimitexceeded" in err or "quotaexceeded" in err or ("quota" in err and "exceeded" in err):
                console.print("[bold yellow]YouTube 24h upload limit still active. Will retry in 30 minutes.[/]")
                if manifest_changed:
                    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
                return False
            console.print(f"[red]Error uploading clip {clip_id}: {ex}[/]")

    if manifest_changed:
        manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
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
