"""Download audio and transcribe first 15 minutes of new podcasts:
1. Raj Shamani ft. Amit Dubey (3fsfXa-x1k8) - Hindi Hacker
2. Raj Shamani ft. Saket Modi (6mD_rWTTLU0) - Hindi Dark Web / Hacker
3. Raj Shamani ft. Trishneet Arora (JiNHP5ZwiaI) - Hindi Cybersecurity
4. JRE #1368 ft. Edward Snowden (efs3QRr8LWw) - English Hacker / NSA
"""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import yt_dlp
from faster_whisper import WhisperModel
from factory.utils import hinglish, media

PODCASTS = [
    {
        "ytid": "3fsfXa-x1k8",
        "title": "Your OTP Is Not Safe: Bank Account & Phone Hacking | Amit Dubey | FO423",
        "channel": "@rajshamani",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=3fsfXa-x1k8",
    },
    {
        "ytid": "6mD_rWTTLU0",
        "title": "What Is Dark Web, Internet & Hacking Your Phone | Saket Modi | FO265",
        "channel": "@rajshamani",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=6mD_rWTTLU0",
    },
    {
        "ytid": "JiNHP5ZwiaI",
        "title": "TOP Cybersecurity Expert On Cyber Crimes & Data Hacking | Trishneet Arora | FO46",
        "channel": "@rajshamani",
        "lang": "hi",
        "url": "https://www.youtube.com/watch?v=JiNHP5ZwiaI",
    },
    {
        "ytid": "efs3QRr8LWw",
        "title": "Joe Rogan Experience #1368 - Edward Snowden",
        "channel": "@joerogan",
        "lang": "en",
        "url": "https://www.youtube.com/watch?v=efs3QRr8LWw",
    },
]

print("Initializing Whisper model...")
model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=6)

for p in PODCASTS:
    ytid = p["ytid"]
    tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
    audio_path = ROOT / "workdir" / f"{ytid}.wav"
    
    if tpath.exists() and len(json.load(open(tpath, encoding="utf-8"))) > 10:
        print(f"[SKIP] Transcript already exists for {ytid}: {p['title']}")
        continue

    print(f"\n[DOWNLOAD] Audio for {ytid}: {p['title']}")
    # Download 16k mono wav for first 900s (15 mins) using yt-dlp + ffmpeg
    ydl_opts = {
        "format": "ba",
        "outtmpl": str(ROOT / "workdir" / f"{ytid}_raw.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([p["url"]])
    
    # Find downloaded raw audio
    raw_files = list((ROOT / "workdir").glob(f"{ytid}_raw.*"))
    if not raw_files:
        print(f"[ERROR] Could not find downloaded audio for {ytid}")
        continue
    raw_audio = raw_files[0]
    
    # Extract first 15 mins to 16k mono wav
    print(f"  Extracting first 15 minutes to {audio_path.name}...")
    subprocess.run([
        "ffmpeg", "-y", "-t", "900", "-i", str(raw_audio),
        "-ac", "1", "-ar", "16000", str(audio_path)
    ], capture_output=True, check=True)
    raw_audio.unlink(missing_ok=True)
    
    # Transcribe with faster-whisper
    print(f"  Transcribing first 15 minutes with Whisper ({p['lang']})...")
    t0 = time.time()
    segments, _ = model.transcribe(
        str(audio_path),
        language=p["lang"],
        word_timestamps=True,
        vad_filter=True,
    )
    
    chunk_out = []
    is_hi = (p["lang"] == "hi")
    for seg in segments:
        text = hinglish.to_hinglish(seg.text.strip()) if is_hi else seg.text.strip()
        words = []
        for w in (seg.words or []):
            ww = hinglish.to_hinglish(w.word) if is_hi else w.word
            words.append({"start": round(w.start, 2), "end": round(w.end, 2), "word": ww})
        chunk_out.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": text, "words": words})
    
    with open(tpath, "w", encoding="utf-8") as f:
        json.dump(chunk_out, f, indent=2, ensure_ascii=False)
    
    print(f"  ✓ Saved {len(chunk_out)} segments to {tpath.name} in {time.time() - t0:.1f}s")

print("\n✓ All new podcast transcripts prepared!")
