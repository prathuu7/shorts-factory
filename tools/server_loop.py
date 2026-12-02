"""24/7 Autonomous Ubuntu Server Loop: Video Production + YouTube Scheduling.

Runs continuously in the background (e.g. inside `tmux`):
1. Syncs scheduled clips from `schedule_manifest.json` to YouTube server-side.
2. Monitors queue levels across Hindi Podcasts, English Podcasts, and Courtroom
   shorts. Whenever any bucket drops below `TARGET_PER_BUCKET`, downloads a
   fresh PG-safe source video, generates clips with captions & QA, and updates
   `schedule_manifest.json`.
3. Cleans up large raw source downloads after rendering so VM disk stays free.

Usage:
    ./.venv/bin/python tools/server_loop.py            # run 24/7 loop
    ./.venv/bin/python tools/server_loop.py --once     # single check & exit
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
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
from factory.agents import editor, finder, finishing_editor, trend_scout
from factory.config import WORK, cfg
from factory.utils import media, safety
from tools.auto_sync_scheduler import sync_batch
from tools.build_alternating_schedule import build_manifest

console = Console()

SYNC_INTERVAL_S = 1800          # check YouTube upload quota every 30 minutes
PRODUCE_COOLDOWN_S = 6 * 3600   # at most one production attempt per bucket every 6h
TARGET_PER_BUCKET = 40          # keep >=40 ready clips per category (120 total cache)
CLIPS_PER_SOURCE = 6            # max new clips rendered per episode

# Strict PG / Zero 13+ courtroom word filter (extends factory.utils.safety)
COURTROOM_13_PLUS_RE = re.compile(
    r"\b("
    r"sex|sexual|sexually|intercourse|affair|cheating|cheated|slept\s+with|"
    r"bedroom|naked|nude|paternity|dna\s+test|pregnant|pregnancy|mistress|"
    r"baby\s+mama|virgin|orgy|prostitute|stripper|fetish|kink|horny|"
    r"penis|vagina|boobs|breasts|condom|viagra|std|herpes"
    r")\b",
    re.IGNORECASE,
)


def _bucket_counts() -> dict[str, int]:
    """Count ready ('edited') clips per bucket."""
    with db.conn() as c:
        court = c.execute(
            "SELECT COUNT(*) FROM clips WHERE status='edited' AND kind='courtroom'"
        ).fetchone()[0]
        hindi = c.execute(
            """
            SELECT COUNT(*) FROM clips c JOIN sources s ON c.source_id = s.id
            WHERE c.status='edited' AND (c.kind IS NULL OR c.kind != 'courtroom')
              AND (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%' OR s.channel LIKE '%beerbiceps%')
            """
        ).fetchone()[0]
        english = c.execute(
            """
            SELECT COUNT(*) FROM clips c JOIN sources s ON c.source_id = s.id
            WHERE c.status='edited' AND (c.kind IS NULL OR c.kind != 'courtroom')
              AND NOT (s.channel LIKE '%ranveer%' OR s.channel LIKE '%raj%' OR s.channel LIKE '%beerbiceps%')
            """
        ).fetchone()[0]
    return {"courtroom": court, "hindi": hindi, "english": english}


def _cleanup_raw_source(video_path: Path | None) -> None:
    """Remove large downloaded source video/audio from workdir after rendering."""
    if not video_path:
        return
    for p in (video_path, video_path.with_suffix(".wav")):
        try:
            if p.exists() and p.is_file():
                p.unlink()
        except OSError:
            pass


def _approve_top_candidates(max_n: int) -> int:
    cands = db.clips_by_status("candidate")
    approved = 0
    for cand in cands:
        if approved < max_n:
            db.set_clip_status(cand["id"], "approved")
            approved += 1
        else:
            db.set_clip_status(cand["id"], "rejected")
    return approved


def _produce_podcast_bucket(lang: str, needed: int) -> int:
    """Download one fresh Hindi or English podcast, find PG clips, edit, and QA."""
    key = "scheduler.sources_hindi" if lang == "hindi" else "scheduler.sources_english"
    sources = cfg.get(key, []) or []
    if not sources:
        console.print(f"[yellow]No sources configured for {key}.[/]")
        return 0

    url = media.pick_next(sources, skip_urls=db.processed_urls())
    if not url:
        console.print(f"[yellow]No fresh {lang} podcast available right now.[/]")
        return 0

    console.rule(f"[bold cyan]Producing {lang.upper()} Podcast Clips[/]")
    console.print(f"Source: {url}")

    before_ids = {c["id"] for c in db.clips_by_status("edited")}
    finder.find(url)
    take = min(CLIPS_PER_SOURCE, max(1, needed))
    if _approve_top_candidates(take) == 0:
        console.print(f"[yellow]No clean PG candidates found in {url}.[/]")
        return 0

    editor.edit_all()
    new_ids = [c["id"] for c in db.clips_by_status("edited") if c["id"] not in before_ids]
    if new_ids:
        finishing_editor.finish_all(clip_ids=new_ids)

    # Free disk space from raw episode download
    with db.conn() as c:
        row = c.execute("SELECT video_path FROM sources WHERE url=?", (url,)).fetchone()
        if row and row["video_path"]:
            _cleanup_raw_source(Path(row["video_path"]))

    final_new = [c["id"] for c in db.clips_by_status("edited") if c["id"] not in before_ids]
    console.print(f"[bold green]✓ Added {len(final_new)} new {lang} clip(s) to queue.[/]")
    return len(final_new)


def _format_ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = min(99, int(round((sec - int(sec)) * 100)))
    return f"{h:01d}:{m:02d}:{s:02d}.{cs:02d}"


def _is_pg_courtroom_text(text: str) -> bool:
    ok, _ = safety.check_text(text)
    if not ok:
        return False
    return not COURTROOM_13_PLUS_RE.search(text or "")


def _pick_courtroom_windows(transcript: list[dict], max_windows: int = 3) -> list[dict]:
    """Slice 25-42s high-dialogue clean PG segments from a courtroom transcript."""
    windows: list[dict] = []
    if not transcript:
        return windows

    cursor = 0
    while cursor < len(transcript) and len(windows) < max_windows:
        start_t = float(transcript[cursor]["start"])
        texts = []
        words = []
        end_t = start_t
        idx = cursor
        while idx < len(transcript):
            seg = transcript[idx]
            seg_end = float(seg["end"])
            if seg_end - start_t > 42.0 and (end_t - start_t) >= 22.0:
                break
            texts.append(seg.get("text", ""))
            for w in seg.get("words") or []:
                words.append(w)
            end_t = seg_end
            idx += 1
            if end_t - start_t >= 34.0:
                break

        joined = " ".join(texts).strip()
        dur = end_t - start_t
        if 20.0 <= dur <= 46.0 and len(joined.split()) >= 25 and _is_pg_courtroom_text(joined):
            hook_words = [w for w in re.sub(r"[^A-Za-z0-9\s]", "", joined).split()[:7]]
            hook = " ".join(hook_words).title() or "Unbelievable Courtroom Moment"
            windows.append({
                "start": start_t,
                "end": end_t,
                "title": f"{hook}! ⚖️😳 #shorts",
                "caption": f"{joined[:140]}... Clean courtroom justice! #courtroom #judge #shorts",
                "words": words,
            })
            cursor = idx + 2
        else:
            cursor += max(1, idx - cursor)
    return windows


def _render_courtroom_short(src_video: Path, win: dict, out_mp4: Path, work_tmp: Path) -> bool:
    """Render 9:16 vertical courtroom short with -14 LUFS audio & 1-word pop-in captions."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "json", str(src_video)],
        capture_output=True, text=True, check=True,
    )
    stream = json.loads(probe.stdout)["streams"][0]
    sw, sh = int(stream["width"]), int(stream["height"])
    target_ar, src_ar = 9.0 / 16.0, sw / float(sh)

    if abs(src_ar - target_ar) < 0.05:
        vf_crop = "scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"
    elif src_ar > target_ar:
        crop_w = int(sh * 9 / 16)
        x_off = int((sw - crop_w) * 0.5)
        vf_crop = f"crop={crop_w}:{sh}:{x_off}:0,scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"
    else:
        crop_h = int(sw * 16 / 9)
        y_off = int((sh - crop_h) / 2)
        vf_crop = f"crop={sw}:{crop_h}:0:{y_off},scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.10"

    rough_mp4 = work_tmp / f"rough_{out_mp4.stem}.mp4"
    ass_path = work_tmp / f"{out_mp4.stem}.ass"
    dur = win["end"] - win["start"]

    subprocess.run(
        [
            "ffmpeg", "-y", "-ss", f"{win['start']:.2f}", "-t", f"{dur:.2f}",
            "-i", str(src_video), "-vf", vf_crop,
            "-af", "loudnorm=I=-14:LRA=11:TP=-1.5", "-ar", "48000",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k", "-avoid_negative_ts", "make_zero",
            str(rough_mp4),
        ],
        check=True, capture_output=True, text=True,
    )

    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: CourtPop,Arial Black,92,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,0,2,40,40,850,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    raw_words = win.get("words") or []
    rel_words = []
    for w in raw_words:
        token = "".join(ch for ch in (w.get("word") or "").strip().upper() if ch.isalnum() or ch in ("'", "-"))
        if not token:
            continue
        if not _is_pg_courtroom_text(token):
            token = "[BEEP]"
        rel_words.append({
            "word": token,
            "start": max(0.0, float(w["start"]) - win["start"]),
            "end": max(0.0, float(w["end"]) - win["start"]),
        })

    for i, w in enumerate(rel_words):
        ws = w["start"]
        we = min(max(w["end"], ws + 0.15), rel_words[i + 1]["start"]) if i + 1 < len(rel_words) else max(w["end"], ws + 0.25)
        ass_lines.append(f"Dialogue: 0,{_format_ass_time(ws)},{_format_ass_time(we)},CourtPop,,0,0,0,,{w['word']}")

    ass_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")
    escaped_ass = str(ass_path).replace("\\", "/").replace(":", "\\:")

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(rough_mp4),
            "-vf", f"ass='{escaped_ass}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "copy", "-movflags", "+faststart", str(out_mp4),
        ],
        check=True, capture_output=True, text=True,
    )

    for tmp_f in (rough_mp4, ass_path):
        try:
            tmp_f.unlink()
        except OSError:
            pass
    return out_mp4.exists() and out_mp4.stat().st_size > 100_000


def _produce_courtroom_bucket(needed: int) -> int:
    """Download one fresh clean courtroom video and render PG-safe vertical shorts."""
    sources = cfg.get("scheduler.sources_courtroom", []) or []
    if not sources:
        console.print("[yellow]No scheduler.sources_courtroom configured.[/]")
        return 0

    url = media.pick_next(sources, skip_urls=db.processed_urls())
    if not url:
        console.print("[yellow]No fresh courtroom video available right now.[/]")
        return 0

    console.rule("[bold cyan]Producing Clean PG Courtroom Shorts[/]")
    console.print(f"Source: {url}")

    video_path, title, channel = media.download(url)
    bad_title_re = re.compile(
        r"\b(hwid|spoofer|unban|fortnite|valorant|minecraft|gaming|concert|live\s+in|"
        r"bigg\s+boss|knife|murder|shooting|gunshot|rape|assault|sex|paternity|dna|cheat)\b",
        re.IGNORECASE,
    )
    if bad_title_re.search(title or ""):
        console.print(f"[yellow]Skipping non-courtroom/off-policy title: {title}[/]")
        db.upsert_source(url, title, "", [], channel=channel or "Skipped")
        _cleanup_raw_source(video_path)
        return 0

    audio_path = media.extract_audio(video_path)
    transcript = media.transcribe(audio_path)

    src_id = db.upsert_source(url, title, str(video_path), transcript, channel=channel or "Court Unfiltered Daily")
    windows = _pick_courtroom_windows(transcript, max_windows=min(CLIPS_PER_SOURCE, max(1, needed)))
    if not windows:
        console.print("[yellow]No clean PG courtroom segments matched strict filter.[/]")
        _cleanup_raw_source(video_path)
        return 0

    court_out = ROOT / "output" / "courtroom"
    court_tmp = WORK / "courtroom" / "auto_parts"
    court_out.mkdir(parents=True, exist_ok=True)
    court_tmp.mkdir(parents=True, exist_ok=True)

    created = 0
    with db.conn() as c:
        for win in windows:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            out_mp4 = court_out / f"auto_court_{stamp}.mp4"
            if _render_courtroom_short(video_path, win, out_mp4, court_tmp):
                c.execute(
                    """
                    INSERT INTO clips (
                        source_id, start, end, title, reason, score, caption, hashtags,
                        status, rendered_path, created_at, kind
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'edited', ?, ?, 'courtroom')
                    """,
                    (
                        src_id,
                        win["start"],
                        win["end"],
                        win["title"],
                        "Clean PG Civil Courtroom Moment (Zero 13+)",
                        92.0,
                        win["caption"],
                        '["#shorts", "#courtroom", "#judgecaprio", "#judgemathis", "#viral"]',
                        str(out_mp4),
                        datetime.now().isoformat(),
                    ),
                )
                created += 1
        c.commit()

    _cleanup_raw_source(video_path)
    console.print(f"[bold green]✓ Added {created} new PG courtroom short(s) to queue.[/]")
    return created


def _render_pending_approved() -> int:
    """Finish any previously approved clips left unrendered across restarts."""
    approved = db.clips_by_status("approved")
    if not approved:
        return 0
    before = {c["id"] for c in db.clips_by_status("edited")}
    editor.edit_all()
    new_ids = [c["id"] for c in db.clips_by_status("edited") if c["id"] not in before]
    if new_ids:
        finishing_editor.finish_all(clip_ids=new_ids)
    return len(new_ids)


def _prune_stale_workdir() -> None:
    """Remove stale source media files from workdir when no pending clips need them."""
    with db.conn() as c:
        needed_paths = {
            Path(r[0]).stem
            for r in c.execute(
                """
                SELECT DISTINCT s.video_path FROM sources s
                JOIN clips cl ON cl.source_id = s.id
                WHERE cl.status IN ('approved', 'candidate') AND s.video_path IS NOT NULL
                """
            ).fetchall()
            if r[0]
        }
    for p in WORK.iterdir():
        if not p.is_file():
            continue
        if p.suffix in (".mp4", ".webm", ".wav", ".mkv", ".part") and p.stem.split(".")[0] not in needed_paths:
            try:
                p.unlink()
            except OSError:
                pass


def _run_production_pass(last_attempt: dict[str, float], force_produce: bool) -> None:
    produced_total = 0
    try:
        produced_total = _render_pending_approved()
    except Exception as ex:
        console.print(f"[red]Pending render error: {ex}[/]")
    try:
        _prune_stale_workdir()
    except Exception as ex:
        console.print(f"[yellow]Workdir prune warning: {ex}[/]")

    counts = _bucket_counts()
    console.print(
        f"[bold]Queue Status:[/] Courtroom={counts['courtroom']} | "
        f"Hindi={counts['hindi']} | English={counts['english']} (Target={TARGET_PER_BUCKET} each)"
    )

    now_ts = time.time()

    for bucket in ("courtroom", "hindi", "english"):
        need = TARGET_PER_BUCKET - counts[bucket]
        if need <= 0:
            continue
        if not force_produce and (now_ts - last_attempt.get(bucket, 0.0)) < PRODUCE_COOLDOWN_S:
            continue

        last_attempt[bucket] = now_ts
        try:
            if bucket == "courtroom":
                produced_total += _produce_courtroom_bucket(need)
            else:
                try:
                    trend_scout.scout()
                except Exception:
                    pass
                produced_total += _produce_podcast_bucket(bucket, need)
        except Exception as ex:
            console.print(f"[red]Production error for {bucket}: {ex}[/]")

    if produced_total > 0:
        try:
            build_manifest()
            notify.notify("Server Produced Shorts", f"Added {produced_total} new PG clips to schedule.")
        except Exception as ex:
            console.print(f"[red]Manifest refresh error: {ex}[/]")


def run_cycle(last_attempt: dict[str, float], force_produce: bool = False) -> None:
    if force_produce:
        console.rule("[bold cyan]Phase 1/2: Producing New Videos[/]")
        _run_production_pass(last_attempt, force_produce=True)
        console.rule("[bold cyan]Phase 2/2: Syncing Scheduled YouTube Uploads[/]")
        try:
            sync_batch()
        except Exception as ex:
            console.print(f"[red]Upload sync error: {ex}[/]")
        return

    console.rule("[bold cyan]Phase 1/2: Syncing Scheduled YouTube Uploads[/]")
    try:
        sync_batch()
    except Exception as ex:
        console.print(f"[red]Upload sync error: {ex}[/]")

    console.rule("[bold cyan]Phase 2/2: Checking & Producing New Videos[/]")
    _run_production_pass(last_attempt, force_produce=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="24/7 Shorts Factory Autonomous Server")
    parser.add_argument("--once", action="store_true", help="Run one sync + production check and exit")
    parser.add_argument("--produce-now", action="store_true", help="Force production check immediately")
    args = parser.parse_args()

    console.rule("[bold magenta]SHORTS FACTORY — 24/7 AUTONOMOUS SERVER STARTED[/]")
    last_attempt: dict[str, float] = {}

    if args.once:
        run_cycle(last_attempt, force_produce=args.produce_now)
        return

    first = True
    while True:
        run_cycle(last_attempt, force_produce=(first and args.produce_now))
        first = False
        console.print(f"[dim]Sleeping {SYNC_INTERVAL_S // 60} minutes before next cycle...[/]\n")
        time.sleep(SYNC_INTERVAL_S)


if __name__ == "__main__":
    main()
