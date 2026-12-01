"""Fetch 15-minute video and audio slices and transcribe them for next batch of podcasts."""
import json
import subprocess
import sys
import time
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import yt_dlp
from faster_whisper import WhisperModel
from factory.utils import hinglish

TARGET_PODCASTS = [
    {
        "ytid": "hHMSvSqCDKc",
        "title": "Joe Rogan Experience #1003 - Sean Carroll",
        "channel": "@joerogan",
        "lang": "en",
        "url": "https://www.youtube.com/watch?v=hHMSvSqCDKc",
    },
    {
        "ytid": "nnEZVVC4Ap8",
        "title": "Ashneer Grover Shares EASY Hacks To Make A Profitable Business | Shark Tank India | FO23 Raj Shamani",
        "channel": "@rajshamani",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=nnEZVVC4Ap8",
    },
    {
        "ytid": "wieRZoJSVtw",
        "title": "Joe Rogan Experience #1233 - Brian Cox",
        "channel": "@joerogan",
        "lang": "en",
        "url": "https://www.youtube.com/watch?v=wieRZoJSVtw",
    },
    {
        "ytid": "m1DQx1_mweE",
        "title": "Start Business With No Money In India & Business Secrets - Rajiv Talreja | FO368 Raj Shamani",
        "channel": "@rajshamani",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=m1DQx1_mweE",
    },
    {
        "ytid": "r4wQsmAtZoc",
        "title": "Joe Rogan Experience #1428 - Brian Greene",
        "channel": "@joerogan",
        "lang": "en",
        "url": "https://www.youtube.com/watch?v=r4wQsmAtZoc",
    },
    {
        "ytid": "_5rODK60oyA",
        "title": "MULTIPLY Money With Gold IN 2026 | Hacks to Be Rich | Billionaire Prithviraj Kothari on TRS",
        "channel": "@ranveerallahbadia",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=_5rODK60oyA",
    },
]

def download_video_and_audio(item):
    ytid = item["ytid"]
    url = item["url"]
    vid_path = ROOT / "workdir" / f"{ytid}.mp4"
    wav_path = ROOT / "workdir" / f"{ytid}.wav"
    
    # 1. Download 15 min 720p video slice
    if not vid_path.exists() or vid_path.stat().st_size < 10000000:
        print(f"\n[DOWNLOAD VIDEO] {ytid} (15m 720p slice)...")
        opts = {
            "format": "bv*[height<=720]+ba/b",
            "merge_output_format": "mp4",
            "outtmpl": str(ROOT / "workdir" / f"{ytid}.%(ext)s"),
            "download_ranges": yt_dlp.utils.download_range_func(None, [(0, 900)]),
            "force_keyframes_at_cuts": False,
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        print(f"✓ Video ready: {vid_path.name}")
    else:
        print(f"[SKIP VIDEO] {vid_path.name} already exists")

    # 2. Extract 16k mono wav from downloaded video
    if not wav_path.exists() or wav_path.stat().st_size < 1000000:
        print(f"[EXTRACT AUDIO] {wav_path.name}...")
        subprocess.run([
            "ffmpeg", "-y", "-t", "900", "-i", str(vid_path),
            "-vn", "-ac", "1", "-ar", "16000", str(wav_path)
        ], capture_output=True, check=True)
        print(f"✓ Audio ready: {wav_path.name}")
    else:
        print(f"[SKIP AUDIO] {wav_path.name} already exists")

def transcribe(model, item):
    ytid = item["ytid"]
    lang = item["lang"]
    tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
    wav_path = ROOT / "workdir" / f"{ytid}.wav"
    
    if tpath.exists() and tpath.stat().st_size > 500:
        try:
            data = json.load(open(tpath, encoding="utf-8"))
            if len(data) > 10:
                print(f"[SKIP TRANSCRIPT] {tpath.name} already has {len(data)} segments")
                return
        except Exception:
            pass

    print(f"\n[TRANSCRIBE] {ytid} ({lang})...")
    t0 = time.time()
    segments, info = model.transcribe(
        str(wav_path),
        language=lang,
        word_timestamps=True,
        vad_filter=True,
    )

    out = []
    is_hi = (lang == "hi")
    for s in segments:
        text = hinglish.to_hinglish(s.text.strip()) if is_hi else s.text.strip()
        words = []
        for w in (s.words or []):
            ww = hinglish.to_hinglish(w.word) if is_hi else w.word
            words.append({"start": round(w.start, 2), "end": round(w.end, 2), "word": ww})
        out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": text, "words": words})

    with open(tpath, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"✓ Transcribed {len(out)} segments for {ytid} in {time.time() - t0:.1f}s")

def main():
    print("=== Downloading Audio & Video Slices ===")
    for item in TARGET_PODCASTS:
        download_video_and_audio(item)

    print("\n=== Initializing Whisper Model for Transcription ===")
    model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=6)

    for item in TARGET_PODCASTS:
        transcribe(model, item)

    print("\n=== All Next Podcasts Successfully Downloaded and Transcribed! ===")

if __name__ == "__main__":
    main()
