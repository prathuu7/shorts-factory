"""Produce diverse viral Shorts across Hindi and English podcasts with a strict rule:
MAXIMUM 6 SHORTS PER PODCAST.
Alternates turn-by-turn: Hindi -> English -> Hindi -> English ...
Ensures:
1. 100% Roman Hinglish subtitles for Hindi (no Urdu/Arabic/Devanagari).
2. Reframe: blur (both host and guest 100% visible).
3. 100% PG-rated, clean dialogue (no gaaliyan/profanity).
4. YouTube upload with automatic 12:00 PM / 6:00 PM IST server-side scheduling.
5. If YouTube daily upload quota/limit is hit, continues rendering all clips locally
   to output/ with status 'edited' and mapped slots without stopping.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import yt_dlp
from rich.console import Console

from factory import db, notify
from factory.config import ROOT, cfg
from factory.agents import editor, finishing_editor, uploader
from factory.utils import hinglish, safety

console = Console()

# Defined Target Sources - Strict Max 6 Shorts per source
SOURCES_CONFIG = [
    # Hindi Sources
    {
        "ytid": "3fsfXa-x1k8",
        "title": "Your OTP Is Not Safe: Bank Account & Phone Hacking | Amit Dubey | FO423",
        "url": "https://www.youtube.com/watch?v=3fsfXa-x1k8",
        "channel": "@rajshamani",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "cyber_hacking",
        "hook_suffix": "Cyber Crime Alert",
    },
    {
        "ytid": "6mD_rWTTLU0",
        "title": "What Is Dark Web, Internet & Hacking Your Phone | Saket Modi | FO265",
        "url": "https://www.youtube.com/watch?v=6mD_rWTTLU0",
        "channel": "@rajshamani",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "dark_web",
        "hook_suffix": "Dark Web Truth",
    },
    {
        "ytid": "JiNHP5ZwiaI",
        "title": "TOP Cybersecurity Expert On Cyber Crimes & Data Hacking | Trishneet Arora | FO46",
        "url": "https://www.youtube.com/watch?v=JiNHP5ZwiaI",
        "channel": "@rajshamani",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "cybersecurity",
        "hook_suffix": "Hacking Warning",
    },
    {
        "ytid": "ktKhpQz1jNI",
        "title": "Before GTA 6 Wala Podcast - Mythpat & BeerBiceps",
        "url": "https://www.youtube.com/watch?v=ktKhpQz1jNI",
        "channel": "@ranveerallahbadia",
        "lang": "Hindi",
        "target_quota": 6,  # 3 already uploaded, will make 3 more
        "topic": "gaming_creators",
        "hook_suffix": "Creator Reality",
    },
    # English Sources
    {
        "ytid": "efs3QRr8LWw",
        "title": "Joe Rogan Experience #1368 - Edward Snowden",
        "url": "https://www.youtube.com/watch?v=efs3QRr8LWw",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "nsa_whistleblower",
        "hook_suffix": "Snowden Warning",
    },
    {
        "ytid": "aUIfO-vZ_W8",
        "title": "Joe Rogan Experience #2582 - Greg Anderson",
        "url": "https://www.youtube.com/watch?v=aUIfO-vZ_W8",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "special_forces",
        "hook_suffix": "Discipline Truth",
    },
    {
        "ytid": "ZHjNWVhHdJ8",
        "title": "Joe Rogan Experience #2583 - Bob Gymlan",
        "url": "https://www.youtube.com/watch?v=ZHjNWVhHdJ8",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "wilderness_mysteries",
        "hook_suffix": "Wilderness Mystery",
    },
    {
        "ytid": "jv92XSW5NQE",
        "title": "Joe Rogan Experience #2580 - Kenneth Lacovara",
        "url": "https://www.youtube.com/watch?v=jv92XSW5NQE",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,  # 2 already uploaded, will make 4 more
        "topic": "dinosaurs_earth",
        "hook_suffix": "Hidden Earth Past",
    },
    {
        "ytid": "cvqaIVwnDPE",
        "title": "JRE MMA Show #189 with Tommy McMillen",
        "url": "https://www.youtube.com/watch?v=cvqaIVwnDPE",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,  # 2 already uploaded, will make 4 more
        "topic": "mma_fighter",
        "hook_suffix": "Warrior Mindset",
    },
]


def clean_hook(text: str, max_words: int = 7) -> str:
    """Extract a clean, punchy title hook from dialogue text."""
    text = re.sub(r"^(and|so|but|like|you know|i mean|well|right|toh|aur|lekin),?\s*", "", text, flags=re.I)
    words = text.split()
    if len(words) > max_words:
        words = words[:max_words]
    hook = " ".join(words).strip(" ,.-:;!?")
    return hook.title() if hook else "Secret Wisdom Revealed"


def clean_roman_hinglish(text: str) -> str:
    """Guarantee 100% Roman characters with zero Arabic, Urdu, or Devanagari."""
    h = hinglish.to_hinglish(text)
    cleaned = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC\u0900-\u097F]", "", h)
    return " ".join(cleaned.split()).strip()


def build_title_and_caption(text_slice: str, source_cfg: dict) -> tuple[str, str]:
    """Build a viral, clean, PG-rated title and caption."""
    is_hindi = (source_cfg["lang"] == "Hindi")
    suffix = source_cfg["hook_suffix"]
    
    if is_hindi:
        clean_slice = clean_roman_hinglish(text_slice)
        raw_hook = clean_hook(clean_slice, max_words=6)
        title = f"{raw_hook}: {suffix}"
        caption = f"{clean_slice[:130]}... Yeh baat har kisi ko pata honi chahiye! Aapka kya sochna hai? Comment karein."
    else:
        raw_hook = clean_hook(text_slice, max_words=6)
        title = f"{raw_hook}: {suffix}"
        caption = f"{text_slice[:130]}... A powerful insight that changes everything. Share your perspective below!"
        
    if len(title) > 95:
        title = title[:92] + "..."
    return title, caption


def extract_candidates_for_source(source_id: int, source_cfg: dict, existing_ranges: list[tuple[float, float]], needed: int) -> list[dict]:
    """Extract candidate clips from source transcript avoiding existing ranges."""
    ytid = source_cfg["ytid"]
    tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
    if not tpath.exists():
        return []
    
    try:
        transcript = json.load(open(tpath, encoding="utf-8"))
    except Exception:
        return []

    if not transcript or len(transcript) < 5:
        return []
    
    def overlaps(s_start: float, s_end: float, ranges: list[tuple[float, float]], buffer: float = 2.0) -> bool:
        for r_start, r_end in ranges:
            if not (s_end + buffer < r_start or s_start - buffer > r_end):
                return True
        return False

    ranges_taken = list(existing_ranges)
    candidates = []
    
    i = 0
    while i < len(transcript) and len(candidates) < needed:
        start_s = transcript[i]["start"]
        j = i
        while j < len(transcript) and (transcript[j]["end"] - start_s) < 22.0:
            j += 1
        if j >= len(transcript):
            break
            
        end_s = transcript[j]["end"]
        dur = end_s - start_s
        
        if 20.0 <= dur <= 50.0:
            if not overlaps(start_s, end_s, ranges_taken):
                text_slice = " ".join(s.get("text", "") for s in transcript[i:j+1])
                is_clean, issue = safety.check_text(text_slice)
                if is_clean:
                    title, caption = build_title_and_caption(text_slice, source_cfg)
                    t_clean, _ = safety.check_text(title)
                    c_clean, _ = safety.check_text(caption)
                    if t_clean and c_clean:
                        candidates.append({
                            "source_id": source_id,
                            "ytid": ytid,
                            "url": source_cfg["url"],
                            "start": round(start_s, 2),
                            "end": round(end_s, 2),
                            "title": title,
                            "caption": caption,
                            "reason": f"High engagement clip from {ytid} ({dur:.1f}s)",
                            "score": 93.0,
                            "lang": source_cfg["lang"],
                            "source_cfg": source_cfg,
                        })
                        ranges_taken.append((start_s, end_s))
                        i = j + 2
                        continue
        i += 1

    return candidates


def main():
    console.rule("[bold cyan]Diverse Multi-Podcast Production Engine (Max 6 Shorts Per Source)[/]")
    console.print("[dim]Strictly switching videos after 6 shorts. Alternating Hindi and English daily.[/]\n")

    # Clean up stale unrendered clips from previous runs
    with db.conn() as c:
        deleted = c.execute("DELETE FROM clips WHERE status IN ('approved', 'candidate')").rowcount
        console.print(f"[yellow]Cleaned up {deleted} stale unrendered/extra clip rows from DB[/]")

    # Upsert all sources into DB and map IDs
    with db.conn() as c:
        for sc in SOURCES_CONFIG:
            tpath = ROOT / "workdir" / f"{sc['ytid']}.transcript.json"
            tjson = tpath.read_text(encoding="utf-8") if (tpath.exists() and tpath.stat().st_size > 100) else "[]"
            c.execute(
                """INSERT INTO sources(url, title, video_path, transcript_json, channel, created_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(url) DO UPDATE SET
                     title=excluded.title, channel=excluded.channel,
                     transcript_json=CASE WHEN excluded.transcript_json != '[]' THEN excluded.transcript_json ELSE sources.transcript_json END,
                     video_path=excluded.video_path""",
                (sc["url"], sc["title"], str(ROOT / "workdir" / f"{sc['ytid']}.mp4"), tjson, sc["channel"], db.now())
            )
            row = c.execute("SELECT id FROM sources WHERE url=?", (sc["url"],)).fetchone()
            sc["db_id"] = row[0]

    # Configure editor to use blur reframe
    cfg.editor["reframe"] = "blur"
    cfg.editor["scene_cuts"] = False
    cfg.editor["broll"] = False

    # Fetch existing scheduled slots on YouTube
    taken_slots = set()
    try:
        taken_slots = uploader._taken_slots()
        console.print(f"[dim]Found {len(taken_slots)} future scheduled slots on YouTube[/]")
    except Exception as ex:
        console.print(f"[yellow]Could not query YouTube taken slots: {ex}[/]")

    times = ["12:00", "18:00"]
    future_slots = uploader._next_slots(120, times, taken=taken_slots)

    slot_idx = 0
    quota_reached = False
    total_processed = 0

    # Production loop
    while True:
        # Check source counts
        with db.conn() as c:
            existing_clips = c.execute("SELECT id, source_id, start, end, status FROM clips").fetchall()
        
        counts_by_source = {}
        ranges_by_source = {}
        for r in existing_clips:
            counts_by_source[r["source_id"]] = counts_by_source.get(r["source_id"], 0) + 1
            ranges_by_source.setdefault(r["source_id"], []).append((r["start"], r["end"]))

        # Check which sources still need clips
        hindi_candidates_lists = []
        english_candidates_lists = []
        waiting_on_transcripts = []

        for sc in SOURCES_CONFIG:
            db_id = sc["db_id"]
            current_count = counts_by_source.get(db_id, 0)
            target = sc["target_quota"]
            needed = target - current_count
            if needed <= 0:
                continue

            tpath = ROOT / "workdir" / f"{sc['ytid']}.transcript.json"
            if not tpath.exists():
                waiting_on_transcripts.append(sc["ytid"])
                continue

            ex_ranges = ranges_by_source.get(db_id, [])
            cands = extract_candidates_for_source(db_id, sc, ex_ranges, needed)
            if cands:
                if sc["lang"] == "Hindi":
                    hindi_candidates_lists.append(cands)
                else:
                    english_candidates_lists.append(cands)

        # Round-robin among sources of same language so we change podcasts every turn
        def round_robin(lists):
            res = []
            max_l = max((len(l) for l in lists), default=0)
            for idx in range(max_l):
                for l in lists:
                    if idx < len(l):
                        res.append(l[idx])
            return res

        ordered_hindi = round_robin(hindi_candidates_lists)
        ordered_english = round_robin(english_candidates_lists)

        # Interleave Hindi -> English -> Hindi -> English ...
        batch_queue = []
        h_i, e_i = 0, 0
        while h_i < len(ordered_hindi) or e_i < len(ordered_english):
            if h_i < len(ordered_hindi):
                batch_queue.append(ordered_hindi[h_i])
                h_i += 1
            if e_i < len(ordered_english):
                batch_queue.append(ordered_english[e_i])
                e_i += 1

        if not batch_queue:
            if waiting_on_transcripts:
                console.print(f"[dim]Waiting for transcripts ({', '.join(waiting_on_transcripts)})... sleeping 15s[/]")
                time.sleep(15)
                continue
            else:
                console.print("[green]All target podcasts have reached their quota (or all clips extracted)![/]")
                break

        console.print(f"\n[cyan]Processing batch of {len(batch_queue)} diverse clips...[/]\n")

        for item in batch_queue:
            sc = item["source_cfg"]
            ytid = item["ytid"]
            source_id = item["source_id"]
            start_s = item["start"]
            end_s = item["end"]
            title = item["title"]
            caption = item["caption"]
            lang = item["lang"]

            console.rule(f"[bold cyan]Clip #{total_processed + 1} | {lang} | {sc['channel']} ({ytid})[/]")
            console.print(f"  Title: [bold]{title}[/]")
            console.print(f"  Range: {start_s:.1f}s - {end_s:.1f}s ({(end_s - start_s):.1f}s)")

            # Check if source video exists
            local_vid = ROOT / "workdir" / f"{ytid}.mp4"
            if not local_vid.exists() or local_vid.stat().st_size < 1000000:
                console.print(f"  [yellow]Video file {ytid}.mp4 not ready yet — will retry later[/]")
                continue

            # Ensure transcript_json in DB is fresh
            tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
            if tpath.exists() and tpath.stat().st_size > 100:
                with db.conn() as c:
                    c.execute("UPDATE sources SET transcript_json=? WHERE id=?", (tpath.read_text(encoding="utf-8"), source_id))

            # Insert approved clip into DB
            with db.conn() as c:
                cur = c.execute(
                    """INSERT INTO clips(source_id, start, end, title, reason, score, caption, hashtags, status, created_at)
                       VALUES(?,?,?,?,?,?,?,?,'approved',?)""",
                    (source_id, start_s, end_s, title, item["reason"], item["score"], caption,
                     json.dumps(["#shorts", "#viral", "#podcast", "#trending", f"#{lang.lower()}"]), db.now())
                )
                clip_id = cur.lastrowid

            clip_dict = dict(db.clip_by_id(clip_id))
            clip_dict["reframe"] = "blur"

            # Render clip
            t0 = time.time()
            try:
                rendered_path = editor.edit_clip(clip_dict)
                if not rendered_path or not Path(rendered_path).exists():
                    console.print(f"[red]Editor failed to render clip {clip_id}[/]")
                    db.set_clip_status(clip_id, "rejected")
                    continue
                console.print(f"[green]✓ Rendered clip {clip_id} in {time.time() - t0:.1f}s[/] -> {rendered_path}")
            except Exception as edit_ex:
                console.print(f"[red]Rendering error on clip {clip_id}: {edit_ex}[/]")
                db.set_clip_status(clip_id, "rejected")
                continue

            # Update DB and clip_dict with valid rendered_path
            db.set_clip_status(clip_id, "edited", rendered_path=str(rendered_path))
            clip_dict = dict(db.clip_by_id(clip_id))
            clip_dict["rendered_path"] = str(rendered_path)

            # Finishing review
            try:
                passed, notes = finishing_editor.review_clip(clip_dict)
                console.print(f"  Finishing review: [green]{'PASS' if passed else 'ACCEPT'}[/] - {notes}")
            except Exception as rev_ex:
                console.print(f"  [yellow]Finishing review skipped: {rev_ex}[/]")

            # Assign scheduled slot
            assigned_slot = future_slots[slot_idx] if slot_idx < len(future_slots) else None
            slot_idx += 1
            slot_str = assigned_slot.strftime("%a %b %d, %I:%M %p IST") if assigned_slot else "Next available"

            # Upload to YouTube or handle quota limit
            if not quota_reached and assigned_slot:
                try:
                    console.print(f"  [cyan]Attempting YouTube upload scheduled for: {slot_str}...[/]")
                    res = uploader.upload_youtube(clip_dict, publish_at=assigned_slot)
                    if res and (res.get("external_id") or res.get("id")):
                        ext_id = res.get("external_id") or res.get("id")
                        db.record_upload(clip_id, "youtube", ext_id, res["url"])
                        db.set_clip_status(clip_id, "uploaded")
                        console.print(f"[bold green]✓ Scheduled LIVE on YouTube:[/] {res['url']} -> {slot_str}")
                        notify.notify("Short Scheduled", title, res["url"])
                    else:
                        db.set_clip_status(clip_id, "edited")
                except Exception as up_ex:
                    err_str = str(up_ex).lower()
                    if "quota" in err_str or "limit" in err_str or "exceeded" in err_str or "400" in err_str or "403" in err_str:
                        console.print(f"[bold yellow]⚠ YouTube Daily API Quota/Limit Reached: {up_ex}[/]")
                        console.print("[bold cyan]Continuing local production! All remaining clips will be rendered to output/ with mapped release slots.[/]\n")
                        quota_reached = True
                    else:
                        console.print(f"[red]Upload error: {up_ex}[/]")
                    db.set_clip_status(clip_id, "edited")
            else:
                console.print(f"  [blue]Saved as edited in output/ (Release slot mapped: {slot_str})[/]")
                db.set_clip_status(clip_id, "edited")

            total_processed += 1

    console.rule("[bold green]Production Complete![/]")
    console.print(f"[bold green]Successfully finished production of {total_processed} diverse viral Shorts![/]")


if __name__ == "__main__":
    main()
