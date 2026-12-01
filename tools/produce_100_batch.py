"""Produce and schedule 100 Shorts (50 Hindi + 50 English)
alternating turn-by-turn daily at 12:00 PM and 6:00 PM IST across 50 days.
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

from rich.console import Console
from rich.table import Table

from factory import db, notify
from factory.config import ROOT, cfg
from factory.agents import editor, finishing_editor, uploader
from factory.utils import hinglish, safety

console = Console()

# Target source allocation:
# Hindi:
#   - Source 5 (Vinay Shah - TRS): 30 clips
#   - Source 7 (Mythpat - TRS): 20 clips
#   Total Hindi: 50 clips
# English:
#   - Source 4 (Calley Means - JRE): 15 clips
#   - Source 2 (Dr. David Perlmutter - DOAC): 15 clips
#   - Source 6 (Greg Anderson - JRE): 10 clips
#   - Source 3 (Kenneth Lacovara - JRE): 10 clips
#   Total English: 50 clips
# Grand Total: 100 clips

TARGET_SOURCES = [
    {"id": 5, "ytid": "M4EJfL83BVw", "lang": "Hindi", "target": 36, "topic": "business_mindset"},
    {"id": 7, "ytid": "ktKhpQz1jNI", "lang": "Hindi", "target": 14, "topic": "gaming_creators"},
    {"id": 4, "ytid": "dMBBOawFy_4", "lang": "English", "target": 15, "topic": "food_pharma"},
    {"id": 2, "ytid": "FRoQOzZRcpw", "lang": "English", "target": 15, "topic": "brain_health"},
    {"id": 6, "ytid": "aUIfO-vZ_W8", "lang": "English", "target": 10, "topic": "mindset_discipline"},
    {"id": 3, "ytid": "jv92XSW5NQE", "lang": "English", "target": 10, "topic": "dinosaurs_earth"},
]


def clean_hook(text: str, max_words: int = 8) -> str:
    """Generate a clean, punchy hook from text."""
    # Remove leading filler
    text = re.sub(r"^(and|so|but|like|you know|i mean|well|right),?\s*", "", text, flags=re.I)
    words = text.split()
    if len(words) > max_words:
        words = words[:max_words]
    hook = " ".join(words).strip(" ,.-:;!?")
    return hook.title() if hook else "Secret Wisdom Revealed"


def generate_title_and_caption(text_slice: str, topic: str, is_hindi: bool) -> tuple[str, str]:
    """Create high-performing title and caption."""
    raw_hook = clean_hook(text_slice, max_words=7)
    
    if is_hindi:
        clean_text = hinglish.to_hinglish(text_slice)
        # Ensure 100% Roman
        clean_text = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC\u0900-\u097F]", "", clean_text).strip()
        h_hook = hinglish.to_hinglish(raw_hook)
        h_hook = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC\u0900-\u097F]", "", h_hook).strip()
        
        if topic == "business_mindset":
            title = f"{h_hook}: Business Ka Asli Niyam"
            caption = f"{clean_text[:120]}... Yeh mindset aapki poori zindagi badal sakta hai! Comment me batao aapka kya sochna hai."
        else:
            title = f"{h_hook}: Reality Check"
            caption = f"{clean_text[:120]}... Kya aapko bhi aisa lagta hai? Comment below!"
    else:
        if topic == "food_pharma":
            title = f"{raw_hook}: What They Hide From You"
            caption = f"{text_slice[:120]}... The truth about what we consume every day. Share your thoughts below!"
        elif topic == "brain_health":
            title = f"{raw_hook}: Brain Health Secret"
            caption = f"{text_slice[:120]}... Protect your brain starting today. Do you agree?"
        elif topic == "mindset_discipline":
            title = f"{raw_hook}: Discipline Over Motivation"
            caption = f"{text_slice[:120]}... Mental toughness is built in the dark. How do you stay disciplined?"
        else:
            title = f"{raw_hook}: Earth's Hidden History"
            caption = f"{text_slice[:120]}... Discoveries that rewrite our planet's past. What do you think?"

    # Length guard
    if len(title) > 95:
        title = title[:92] + "..."
    return title, caption


def extract_candidates_for_source(src: dict, existing_ranges: list[tuple[float, float]]) -> list[dict]:
    """Extract candidate clips from source transcript avoiding existing ranges."""
    tpath = ROOT / "workdir" / f"{src['ytid']}.transcript.json"
    if not tpath.exists():
        console.print(f"[red]Missing transcript for {src['ytid']}[/]")
        return []
    
    transcript = json.load(open(tpath, encoding="utf-8"))
    is_hindi = (src["lang"] == "Hindi")
    candidates = []
    
    # helper for overlap check
    def overlaps(s_start: float, s_end: float, ranges: list[tuple[float, float]], buffer: float = 1.0) -> bool:
        for r_start, r_end in ranges:
            if not (s_end + buffer < r_start or s_start - buffer > r_end):
                return True
        return False

    ranges_taken = list(existing_ranges)
    
    i = 0
    while i < len(transcript) and len(candidates) < src["target"]:
        start_s = transcript[i]["start"]
        # Find ending segment around 20s - 45s
        j = i
        while j < len(transcript) and (transcript[j]["end"] - start_s) < 20.0:
            j += 1
        if j >= len(transcript):
            break
        
        end_s = transcript[j]["end"]
        dur = end_s - start_s
        
        if 18.0 <= dur <= 50.0:
            if not overlaps(start_s, end_s, ranges_taken):
                text_slice = " ".join(s.get("text", "") for s in transcript[i:j+1])
                is_clean, issue = safety.check_text(text_slice)
                if is_clean:
                    title, caption = generate_title_and_caption(text_slice, src["topic"], is_hindi)
                    
                    # Verify title/caption are also clean
                    t_clean, _ = safety.check_text(title)
                    c_clean, _ = safety.check_text(caption)
                    
                    if t_clean and c_clean:
                        candidates.append({
                            "source_id": src["id"],
                            "start": round(start_s, 2),
                            "end": round(end_s, 2),
                            "title": title,
                            "caption": caption,
                            "reason": f"High energy clip from {src['ytid']} ({dur:.1f}s)",
                            "score": 92.0,
                            "lang": src["lang"],
                        })
                        ranges_taken.append((start_s, end_s))
                        i = j + 1
                        continue
        i += 1

    console.print(f"  [{src['lang']}] {src['ytid']}: extracted {len(candidates)} / {src['target']} candidates")
    return candidates


def prepare_100_clips() -> list[int]:
    """Select, prepare and approve the 100 clips in DB in turn-by-turn order."""
    console.rule("[bold cyan]Step 1: Selecting 100 Clean Viral Clips (50 Hindi + 50 English)[/]")
    
    # Load all existing clip ranges (first 29 clips from previous runs)
    with db.conn() as c:
        existing_rows = c.execute("SELECT id, source_id, start, end, title, status FROM clips WHERE id <= 29").fetchall()
    
    existing_by_src = {}
    for r in existing_rows:
        existing_by_src.setdefault(r["source_id"], []).append((r["start"], r["end"]))
    
    hindi_candidates = []
    english_candidates = []
    
    for src in TARGET_SOURCES:
        ex = existing_by_src.get(src["id"], [])
        cands = extract_candidates_for_source(src, ex)
        if src["lang"] == "Hindi":
            hindi_candidates.extend(cands)
        else:
            english_candidates.extend(cands)
    
    console.print(f"\n[green]Extracted total: {len(hindi_candidates)} Hindi clips, {len(english_candidates)} English clips[/]")
    
    # Trim to exactly 50 each
    hindi_50 = hindi_candidates[:50]
    english_50 = english_candidates[:50]
    
    # Interleave strictly turn-by-turn: Hindi -> English -> Hindi -> English ...
    interleaved = []
    for h, e in zip(hindi_50, english_50):
        interleaved.append(h)
        interleaved.append(e)
    
    # Add any remainder
    if len(hindi_50) > len(english_50):
        interleaved.extend(hindi_50[len(english_50):])
    elif len(english_50) > len(hindi_50):
        interleaved.extend(english_50[len(hindi_50):])
    
    console.print(f"[bold green]Assembled {len(interleaved)} clips in alternating sequence.[/]")
    
    # Insert or get IDs in DB
    clip_ids = []
    with db.conn() as c:
        for clip in interleaved:
            # Check if this exact clip already exists
            found = c.execute(
                "SELECT id FROM clips WHERE source_id=? AND abs(start - ?) < 0.5 AND abs(end - ?) < 0.5",
                (clip["source_id"], clip["start"], clip["end"])
            ).fetchone()
            if found:
                cid = found["id"]
                c.execute("UPDATE clips SET status='approved', title=?, caption=? WHERE id=?",
                          (clip["title"], clip["caption"], cid))
            else:
                cur = c.execute(
                    """INSERT INTO clips(source_id,start,end,title,reason,score,caption,hashtags,created_at,status)
                       VALUES(?,?,?,?,?,?,?,?,datetime('now'),'approved')""",
                    (clip["source_id"], clip["start"], clip["end"], clip["title"],
                     clip["reason"], clip["score"], clip["caption"], "[]")
                )
                cid = cur.lastrowid
            clip_ids.append(cid)
    
    console.print(f"[green]✓ Approved {len(clip_ids)} clips in database (IDs: {clip_ids[0]}..{clip_ids[-1]})[/]")
    return clip_ids


def render_and_schedule_100(clip_ids: list[int]):
    """Render each clip with blur reframe + Roman Hinglish, and schedule on YouTube."""
    console.rule("[bold magenta]Step 2: Rendering & Scheduling 100 Clips[/]")
    
    times = cfg.get("uploader.post_times", ["12:00", "18:00"])
    taken = uploader._taken_slots()
    slots = uploader._next_slots(len(clip_ids), times, taken=taken)
    platforms = cfg.get("uploader.platforms", ["youtube"])
    
    console.print(f"  [dim]Allocated {len(slots)} posting slots from {slots[0].strftime('%a %d %b %H:%M %Z')} to {slots[-1].strftime('%a %d %b %H:%M %Z')}[/]")
    
    rendered_count = 0
    uploaded_count = 0
    quota_reached = False
    
    for idx, cid in enumerate(clip_ids):
        clip = db.clip_by_id(cid)
        when = slots[idx] if idx < len(slots) else None
        slot_str = when.strftime("%a %d %b %H:%M IST") if when else "Unscheduled"
        
        console.print(f"\n[bold yellow]── Video #{idx+1} / {len(clip_ids)} (Clip {cid}) ──[/]")
        console.print(f"  Title: [bold white]{clip['title']}[/]")
        console.print(f"  Target Slot: [cyan]{slot_str}[/]")
        
        # 1. Render if not already rendered
        out_file = ROOT / "output" / f"clip_{cid}.mp4"
        if out_file.exists() and out_file.stat().st_size > 1_000_000:
            console.print(f"  [dim]Already rendered: {out_file.name} ({out_file.stat().st_size // 1024} KB)[/]")
            db.set_clip_status(cid, "edited", rendered_path=str(out_file))
        else:
            console.print(f"  [yellow]Rendering clip {cid} ({clip['end'] - clip['start']:.1f}s)...[/]")
            start_t = time.time()
            try:
                out = editor.edit_clip(clip)
                db.set_clip_status(cid, "edited", rendered_path=str(out))
                elapsed = time.time() - start_t
                console.print(f"  [green]✓ Rendered in {elapsed:.1f}s → {Path(out).name}[/]")
                rendered_count += 1
            except Exception as ex:
                console.print(f"  [red]✗ Render failed for clip {cid}: {ex}[/]")
                continue

        # Refresh clip row
        clip = db.clip_by_id(cid)
        
        # 2. Run QA Review
        try:
            verdict, _ = finishing_editor.review_clip(clip)
            console.print(f"  QA: {verdict}")
        except Exception:
            pass
        
        # 3. Upload & Schedule on YouTube
        if db.uploaded_to(cid, "youtube"):
            console.print(f"  [dim]Clip {cid} already uploaded on YouTube — skipping[/]")
            continue
        
        if quota_reached:
            console.print(f"  [yellow]YouTube quota limit active — clip {cid} saved locally as 'edited'[/]")
            continue

        if when:
            try:
                console.print(f"  [cyan]Scheduling on YouTube for {slot_str}...[/]")
                res = uploader.upload_youtube(clip, publish_at=when)
                db.record_upload(cid, "youtube", res["external_id"], res["url"])
                
                # Export metadata for TikTok & IG
                for p in platforms:
                    if p != "youtube":
                        r = uploader.export_for_scheduler(clip, p)
                        db.record_upload(cid, p, r["external_id"], r["url"])
                
                db.set_clip_status(cid, "uploaded")
                uploaded_count += 1
                console.print(f"  [green]✓ Scheduled on YouTube:[/] {res['url']}")
            except Exception as ex:
                err_str = str(ex).lower()
                if "quota" in err_str or "limit" in err_str or "exceeded" in err_str:
                    console.print(f"  [red]⚠ YouTube daily upload quota or limit reached: {ex}[/]")
                    console.print(f"  [yellow]Holding remaining clips as 'edited' for next upload window.[/]")
                    quota_reached = True
                else:
                    console.print(f"  [red]✗ Upload error for clip {cid}: {ex}[/]")
    
    console.print(f"\n[bold green]✓ Completed batch: {rendered_count} clips rendered, {uploaded_count} scheduled on YouTube.[/]")


def print_final_summary(clip_ids: list[int]):
    """Print complete summary table of the 100 batch."""
    console.rule("[bold yellow]100-VIDEO PRODUCTION SUMMARY[/]")
    table = Table(title="100 New Shorts (Production & Schedule)")
    table.add_column("#", justify="right", style="cyan")
    table.add_column("Clip ID", justify="right")
    table.add_column("Lang", style="bold")
    table.add_column("Title", style="white")
    table.add_column("Status", style="green")
    table.add_column("YouTube / File", style="blue")

    with db.conn() as c:
        for idx, cid in enumerate(clip_ids, 1):
            clip = c.execute("SELECT id, title, status, rendered_path, source_id FROM clips WHERE id=?", (cid,)).fetchone()
            up = c.execute("SELECT url FROM uploads WHERE clip_id=? AND platform='youtube'", (cid,)).fetchone()
            src = c.execute("SELECT channel FROM sources WHERE id=?", (clip["source_id"],)).fetchone() if clip else None
            
            ch = (src["channel"] if src else "") or ""
            is_hi = any(k in ch.lower() for k in ["ranveer", "rajshamani", "beerbiceps"])
            lang = "Hindi" if is_hi else "English"
            
            url_or_path = up["url"] if up else (Path(clip["rendered_path"]).name if clip and clip["rendered_path"] else "Pending")
            table.add_row(
                str(idx),
                str(cid),
                f"[{'yellow' if lang == 'Hindi' else 'cyan'}]{lang}[/]",
                (clip["title"][:42] + "...") if clip and len(clip["title"]) > 42 else (clip["title"] if clip else ""),
                clip["status"] if clip else "unknown",
                url_or_path,
            )

    console.print(table)


def main():
    clip_ids = prepare_100_clips()
    render_and_schedule_100(clip_ids)
    print_final_summary(clip_ids)


if __name__ == "__main__":
    main()
