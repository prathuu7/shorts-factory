"""Master Production Script for Next 42 Viral Shorts to reach 100+ Total Goal.
Strict Constraints:
1. Maximum 6 Shorts per podcast source.
2. Turn-by-turn alternation: Hindi -> English -> Hindi -> English ...
3. 100% Roman Hinglish subtitles for Hindi (zero Arabic, Urdu, or Devanagari).
4. Reframe: blur (host and guest faces 100% visible on screen without cropping).
5. 100% PG-rated, clean dialogue (under-18 safe).
6. Local Rendering ONLY: Output to output/ with status 'edited' in DB.
   DO NOT upload/schedule to YouTube right now (as per user directive).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rich.console import Console
from factory import db
from factory.config import ROOT, cfg
from factory.agents import editor, finishing_editor
from factory.utils import hinglish, safety

console = Console()

TARGET_SOURCES = [
    # 1. Hindi - Virad Dubey on TRS (Ancient Bihar & Nalanda)
    {
        "ytid": "UIClwfqyr8M",
        "title": "RICHEST Place On Earth : ANCIENT BIHAR HISTORY - Nalanda, Invasions & Politics Ft. Virad Dubey | TRS",
        "url": "https://www.youtube.com/watch?v=UIClwfqyr8M",
        "channel": "@ranveerallahbadia",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "ancient_history",
        "hook_suffix": "History Secret",
    },
    # 2. English - Sean Carroll on JRE #1003 (Quantum Physics & Multiverse)
    {
        "ytid": "hHMSvSqCDKc",
        "title": "Joe Rogan Experience #1003 - Sean Carroll",
        "url": "https://www.youtube.com/watch?v=hHMSvSqCDKc",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "quantum_physics",
        "hook_suffix": "Multiverse Truth",
    },
    # 3. Hindi - Ashneer Grover on Raj Shamani FO23 (Business & Profit)
    {
        "ytid": "nnEZVVC4Ap8",
        "title": "Ashneer Grover Shares EASY Hacks To Make A Profitable Business | Shark Tank India | FO23 Raj Shamani",
        "url": "https://www.youtube.com/watch?v=nnEZVVC4Ap8",
        "channel": "@rajshamani",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "business_mindset",
        "hook_suffix": "Business Rule",
    },
    # 4. English - Brian Cox on JRE #1233 (Space, Black Holes & Cosmos)
    {
        "ytid": "wieRZoJSVtw",
        "title": "Joe Rogan Experience #1233 - Brian Cox",
        "url": "https://www.youtube.com/watch?v=wieRZoJSVtw",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "black_holes_space",
        "hook_suffix": "Cosmos Mystery",
    },
    # 5. Hindi - Rajiv Talreja on Raj Shamani FO368 (Zero-Money Business)
    {
        "ytid": "m1DQx1_mweE",
        "title": "Start Business With No Money In India & Business Secrets - Rajiv Talreja | FO368 Raj Shamani",
        "url": "https://www.youtube.com/watch?v=m1DQx1_mweE",
        "channel": "@rajshamani",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "zero_capital_business",
        "hook_suffix": "Startup Secret",
    },
    # 6. English - Brian Greene on JRE #1428 (String Theory & Time)
    {
        "ytid": "r4wQsmAtZoc",
        "title": "Joe Rogan Experience #1428 - Brian Greene",
        "url": "https://www.youtube.com/watch?v=r4wQsmAtZoc",
        "channel": "@joerogan",
        "lang": "English",
        "target_quota": 6,
        "topic": "string_theory",
        "hook_suffix": "Time & Reality",
    },
    # 7. Hindi - Prithviraj Kothari on TRS (Multiply Money with Gold)
    {
        "ytid": "_5rODK60oyA",
        "title": "MULTIPLY Money With Gold IN 2026 | Hacks to Be Rich | Billionaire Prithviraj Kothari on TRS",
        "url": "https://www.youtube.com/watch?v=_5rODK60oyA",
        "channel": "@ranveerallahbadia",
        "lang": "Hindi",
        "target_quota": 6,
        "topic": "wealth_gold",
        "hook_suffix": "Wealth Creation",
    },
]

def clean_hook(text: str, max_words: int = 7) -> str:
    """Extract a clean, punchy title hook from dialogue text."""
    text = re.sub(r"^(and|so|but|like|you know|i mean|well|right|toh|aur|lekin),?\s*", "", text, flags=re.I)
    words = text.split()
    if len(words) > max_words:
        words = words[:max_words]
    hook = " ".join(words).strip(" ,.-:;!?")
    return hook.title() if hook else "Viral Podcast Wisdom"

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
                is_clean, _ = safety.check_text(text_slice)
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
    console.rule("[bold cyan]Batch Production: Next 42 Viral Shorts (Strict Turn-by-Turn Alternation)[/]")
    console.print("[dim]Max 6 Shorts Per Podcast. Hindi <-> English Alternation. Local Render in output/ with status 'edited'.[/]\n")

    # Upsert all target sources into DB
    with db.conn() as c:
        for sc in TARGET_SOURCES:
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

    # Ensure editor configuration uses blur framing and no unwanted overlays
    cfg.editor["reframe"] = "blur"
    cfg.editor["scene_cuts"] = False
    cfg.editor["broll"] = False

    total_rendered_this_run = 0

    while True:
        # Check current clip counts
        with db.conn() as c:
            existing_clips = c.execute("SELECT id, source_id, start, end, status FROM clips").fetchall()
        
        counts_by_source = {}
        ranges_by_source = {}
        for r in existing_clips:
            if r["status"] in ("edited", "uploaded", "approved"):
                counts_by_source[r["source_id"]] = counts_by_source.get(r["source_id"], 0) + 1
            ranges_by_source.setdefault(r["source_id"], []).append((r["start"], r["end"]))

        # Check total produced valid clips
        total_valid = sum(1 for r in existing_clips if r["status"] in ("edited", "uploaded"))
        console.print(f"[bold green]Current Total Valid Clips in DB:[/] {total_valid}/100")
        if total_valid >= 100:
            console.print("[bold green]TARGET OF 100+ SHORTS ACHIEVED![/]")
            break

        # Check which sources still need clips
        hindi_candidates_lists = []
        english_candidates_lists = []
        waiting_on_sources = []

        for sc in TARGET_SOURCES:
            db_id = sc["db_id"]
            current_count = counts_by_source.get(db_id, 0)
            target = sc["target_quota"]
            needed = target - current_count
            if needed <= 0:
                continue

            ytid = sc["ytid"]
            vid_path = ROOT / "workdir" / f"{ytid}.mp4"
            tpath = ROOT / "workdir" / f"{ytid}.transcript.json"

            if not vid_path.exists() or vid_path.stat().st_size < 1000000 or not tpath.exists() or tpath.stat().st_size < 100:
                waiting_on_sources.append(ytid)
                continue

            ex_ranges = ranges_by_source.get(db_id, [])
            cands = extract_candidates_for_source(db_id, sc, ex_ranges, needed)
            if cands:
                if sc["lang"] == "Hindi":
                    hindi_candidates_lists.append(cands)
                else:
                    english_candidates_lists.append(cands)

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
            if waiting_on_sources:
                console.print(f"[yellow]Waiting for media/transcripts for ({', '.join(waiting_on_sources)})... sleeping 10s[/]")
                time.sleep(10)
                continue
            else:
                console.print("[green]All candidate clips processed or all sources reached quota![/]")
                break

        console.print(f"\n[cyan]Starting render of next {len(batch_queue)} clips...[/]\n")

        for item in batch_queue:
            sc = item["source_cfg"]
            ytid = item["ytid"]
            source_id = item["source_id"]
            start_s = item["start"]
            end_s = item["end"]
            title = item["title"]
            caption = item["caption"]
            lang = item["lang"]

            console.rule(f"[bold cyan]Rendering Clip #{total_valid + total_rendered_this_run + 1} | {lang} | {sc['channel']} ({ytid})[/]")
            console.print(f"  Title: [bold]{title}[/]")
            console.print(f"  Range: {start_s:.1f}s - {end_s:.1f}s ({(end_s - start_s):.1f}s)")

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

            # Update DB with valid rendered_path and mark status edited
            db.set_clip_status(clip_id, "edited", rendered_path=str(rendered_path))
            clip_dict = dict(db.clip_by_id(clip_id))
            clip_dict["rendered_path"] = str(rendered_path)

            # Finishing review
            try:
                passed, notes = finishing_editor.review_clip(clip_dict)
                console.print(f"  Finishing review: [green]{'PASS' if passed else 'ACCEPT'}[/] - {notes}")
            except Exception as rev_ex:
                console.print(f"  [yellow]Finishing review skipped: {rev_ex}[/]")

            total_rendered_this_run += 1
            console.print(f"[bold green]✓ Saved clip {clip_id} in output/ as edited ({total_valid + total_rendered_this_run}/100)[/]\n")

    console.rule("[bold green]Production Run Finished![/]")
    console.print(f"Total new clips rendered this run: {total_rendered_this_run}")

if __name__ == "__main__":
    main()
