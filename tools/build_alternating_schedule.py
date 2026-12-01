"""Build schedule_manifest.json with alternating Podcast & Courtroom days.

Rules:
- 2 posts/day at 12:00 PM IST and 09:00 PM IST.
- Respects slots already scheduled on YouTube (_taken_slots) so days that
  already have 2+ scheduled posts are skipped and taken times are never
  double-booked.
- Prioritizes Courtroom shorts on the earliest open slots so cached courtroom
  clips start publishing right away, alternating Podcast Day (12pm Hindi,
  9pm English) and Courtroom Day (12pm & 9pm Courtroom).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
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

from factory import db
from factory.agents import uploader
from factory.config import resolve_media_path

IST = timezone(timedelta(hours=5, minutes=30))


def _load_edited_queues() -> tuple[list[dict], list[dict], list[dict]]:
    with db.conn() as c:
        court_rows = c.execute(
            """
            SELECT c.id, c.title, COALESCE(s.channel, 'Court Unfiltered Daily') AS channel, c.rendered_path
            FROM clips c LEFT JOIN sources s ON c.source_id = s.id
            WHERE c.status='edited' AND c.kind='courtroom' AND c.rendered_path IS NOT NULL
            ORDER BY c.id ASC
            """
        ).fetchall()

        hindi_rows = c.execute(
            """
            SELECT c.id, c.title, s.channel, c.rendered_path
            FROM clips c JOIN sources s ON c.source_id = s.id
            WHERE c.status='edited' AND (c.kind IS NULL OR c.kind != 'courtroom')
              AND (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%' OR s.channel LIKE '%beerbiceps%')
              AND c.rendered_path IS NOT NULL
            ORDER BY c.id ASC
            """
        ).fetchall()

        english_rows = c.execute(
            """
            SELECT c.id, c.title, s.channel, c.rendered_path
            FROM clips c JOIN sources s ON c.source_id = s.id
            WHERE c.status='edited' AND (c.kind IS NULL OR c.kind != 'courtroom')
              AND NOT (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%' OR s.channel LIKE '%beerbiceps%')
              AND c.rendered_path IS NOT NULL
            ORDER BY c.id ASC
            """
        ).fetchall()

    def _to_dicts(rows):
        out = []
        for r in rows:
            d = dict(r)
            if resolve_media_path(d["rendered_path"]).exists():
                out.append(d)
        return out

    return _to_dicts(court_rows), _to_dicts(hindi_rows), _to_dicts(english_rows)


def build_manifest() -> list[dict]:
    court_clips, hindi_clips, english_clips = _load_edited_queues()
    print(
        f"Loaded {len(court_clips)} Courtroom, "
        f"{len(hindi_clips)} Hindi Podcast, and "
        f"{len(english_clips)} English Podcast edited clips."
    )

    taken_dts = set()
    try:
        taken_dts = {dt.astimezone(IST) for dt in uploader._taken_slots()}
    except Exception:
        pass

    taken_per_day = Counter(dt.date() for dt in taken_dts)

    now_ist = datetime.now(IST)
    curr_date = now_ist.date()
    c_idx = h_idx = e_idx = 0

    # Start with Courtroom day so queued courtroom shorts begin publishing immediately
    want_courtroom_day = True
    manifest: list[dict] = []
    days_checked = 0

    while (c_idx < len(court_clips) or h_idx < len(hindi_clips) or e_idx < len(english_clips)) and days_checked < 180:
        days_checked += 1
        # Respect max 2 scheduled posts per day including what's already on YouTube
        if taken_per_day[curr_date] >= 2:
            curr_date += timedelta(days=1)
            continue

        day_candidates = [
            datetime(curr_date.year, curr_date.month, curr_date.day, 12, 0, tzinfo=IST),
            datetime(curr_date.year, curr_date.month, curr_date.day, 21, 0, tzinfo=IST),
        ]
        open_slots = []
        for slot_dt in day_candidates:
            if slot_dt <= now_ist + timedelta(minutes=20):
                continue
            if any(abs((slot_dt - tk).total_seconds()) < 1800 for tk in taken_dts):
                continue
            open_slots.append(slot_dt)

        capacity = max(0, 2 - taken_per_day[curr_date])
        open_slots = open_slots[:capacity]

        if not open_slots:
            curr_date += timedelta(days=1)
            continue

        use_court = want_courtroom_day and c_idx < len(court_clips)
        if not want_courtroom_day and h_idx >= len(hindi_clips) and e_idx >= len(english_clips) and c_idx < len(court_clips):
            use_court = True

        for slot_dt in open_slots:
            is_noon = slot_dt.hour < 16
            slot_label = slot_dt.strftime("%Y-%m-%d %I:%M %p IST")

            if use_court and c_idx < len(court_clips):
                clip = court_clips[c_idx]
                c_idx += 1
                manifest.append({
                    "day_type": "Courtroom",
                    "slot": slot_label,
                    "slot_iso": slot_dt.isoformat(),
                    "clip_id": clip["id"],
                    "title": clip["title"],
                    "language": "English",
                    "channel": clip["channel"],
                    "file": str(resolve_media_path(clip["rendered_path"])),
                })
            else:
                if is_noon and h_idx < len(hindi_clips):
                    clip = hindi_clips[h_idx]
                    lang = "Hindi"
                    h_idx += 1
                elif not is_noon and e_idx < len(english_clips):
                    clip = english_clips[e_idx]
                    lang = "English"
                    e_idx += 1
                elif h_idx < len(hindi_clips):
                    clip = hindi_clips[h_idx]
                    lang = "Hindi"
                    h_idx += 1
                elif e_idx < len(english_clips):
                    clip = english_clips[e_idx]
                    lang = "English"
                    e_idx += 1
                elif c_idx < len(court_clips):
                    clip = court_clips[c_idx]
                    c_idx += 1
                    manifest.append({
                        "day_type": "Courtroom",
                        "slot": slot_label,
                        "slot_iso": slot_dt.isoformat(),
                        "clip_id": clip["id"],
                        "title": clip["title"],
                        "language": "English",
                        "channel": clip["channel"],
                        "file": str(resolve_media_path(clip["rendered_path"])),
                    })
                    continue
                else:
                    break

                manifest.append({
                    "day_type": "Podcast",
                    "slot": slot_label,
                    "slot_iso": slot_dt.isoformat(),
                    "clip_id": clip["id"],
                    "title": clip["title"],
                    "language": lang,
                    "channel": clip["channel"],
                    "file": str(resolve_media_path(clip["rendered_path"])),
                })

        want_courtroom_day = not want_courtroom_day
        curr_date += timedelta(days=1)

    out_path = ROOT / "schedule_manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    court_n = sum(1 for m in manifest if m["day_type"] == "Courtroom")
    pod_n = sum(1 for m in manifest if m["day_type"] == "Podcast")
    print(f"SUCCESS! Wrote {len(manifest)} slots to schedule_manifest.json ({court_n} Courtroom, {pod_n} Podcast).")
    if manifest:
        print(f"Schedule window: {manifest[0]['slot']} -> {manifest[-1]['slot']}")
    return manifest


if __name__ == "__main__":
    build_manifest()
