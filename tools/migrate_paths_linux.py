"""Remap Windows paths in factory.db and schedule_manifest.json to the current OS root."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from factory.config import resolve_media_path


def migrate_db() -> tuple[int, int]:
    db_path = ROOT / "factory.db"
    if not db_path.exists():
        print("factory.db not found — skipping DB migration.")
        return 0, 0

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    rows = cur.execute("SELECT id, rendered_path FROM clips WHERE rendered_path IS NOT NULL AND rendered_path != ''").fetchall()
    updated = 0
    missing = 0
    for clip_id, raw_path in rows:
        resolved = resolve_media_path(raw_path)
        if resolved.exists():
            new_str = str(resolved)
            if new_str != raw_path:
                cur.execute("UPDATE clips SET rendered_path = ? WHERE id = ?", (new_str, clip_id))
                updated += 1
        else:
            missing += 1
    conn.commit()
    conn.close()
    return updated, missing


def migrate_manifest() -> tuple[int, int]:
    manifest_path = ROOT / "schedule_manifest.json"
    if not manifest_path.exists():
        print("schedule_manifest.json not found — skipping manifest migration.")
        return 0, 0

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    updated = 0
    missing = 0
    for entry in data:
        raw_file = entry.get("file")
        if not raw_file:
            continue
        resolved = resolve_media_path(raw_file)
        if resolved.exists():
            new_str = str(resolved)
            if new_str != raw_file:
                entry["file"] = new_str
                updated += 1
        else:
            missing += 1
    manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return updated, missing


def main() -> None:
    db_up, db_miss = migrate_db()
    mf_up, mf_miss = migrate_manifest()
    print(f"DB updated: {db_up} paths (missing on disk: {db_miss})")
    print(f"Manifest updated: {mf_up} paths (missing on disk: {mf_miss})")


if __name__ == "__main__":
    main()
