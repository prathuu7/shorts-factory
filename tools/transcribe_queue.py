"""Background transcription worker.
Watches workdir/ for audio slices and transcribes them using faster-whisper.
Hindi audio is automatically transliterated to 100% Roman Hinglish.
"""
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

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from faster_whisper import WhisperModel
from factory.utils import hinglish

SOURCES_TO_TRANSCRIBE = [
    {"ytid": "hHMSvSqCDKc", "lang": "en"},
    {"ytid": "nnEZVVC4Ap8", "lang": "hi"},
    {"ytid": "wieRZoJSVtw", "lang": "en"},
    {"ytid": "m1DQx1_mweE", "lang": "hi"},
    {"ytid": "r4wQsmAtZoc", "lang": "en"},
    {"ytid": "_5rODK60oyA", "lang": "hi"},
]

def clean_roman_hinglish(text: str) -> str:
    h = hinglish.to_hinglish(text)
    cleaned = re.sub(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFEFC\u0900-\u097F]", "", h)
    return " ".join(cleaned.split()).strip()

def main():
    print("[TRANSCRIPTION WORKER] Starting...")
    model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=6)
    print("[TRANSCRIPTION WORKER] Model loaded.")

    completed = set()
    while len(completed) < len(SOURCES_TO_TRANSCRIBE):
        for item in SOURCES_TO_TRANSCRIBE:
            ytid = item["ytid"]
            if ytid in completed:
                continue

            tpath = ROOT / "workdir" / f"{ytid}.transcript.json"
            wav_path = ROOT / "workdir" / f"{ytid}.wav"

            if tpath.exists() and tpath.stat().st_size > 1000:
                try:
                    data = json.load(open(tpath, encoding="utf-8"))
                    if len(data) >= 10:
                        print(f"[EXISTS] Transcript ready for {ytid} ({len(data)} segments)")
                        completed.add(ytid)
                        continue
                except Exception:
                    pass

            if not wav_path.exists() or wav_path.stat().st_size < 1000000:
                # Audio not ready yet
                continue

            print(f"\n[TRANSCRIBING] {ytid} ({item['lang']})...")
            t0 = time.time()
            is_hi = (item["lang"] == "hi")
            segments, info = model.transcribe(
                str(wav_path),
                language=item["lang"],
                word_timestamps=True,
                vad_filter=True,
            )

            out = []
            for s in segments:
                raw_text = s.text.strip()
                text = clean_roman_hinglish(raw_text) if is_hi else raw_text
                words = []
                for w in (s.words or []):
                    w_text = clean_roman_hinglish(w.word) if is_hi else w.word
                    words.append({"start": round(w.start, 2), "end": round(w.end, 2), "word": w_text})
                out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": text, "words": words})

            with open(tpath, "w", encoding="utf-8") as f:
                json.dump(out, f, indent=2, ensure_ascii=False)
            print(f"✓ Saved {len(out)} segments for {ytid} in {time.time() - t0:.1f}s")
            completed.add(ytid)

        if len(completed) < len(SOURCES_TO_TRANSCRIBE):
            time.sleep(5)

    print("\n[TRANSCRIPTION WORKER] All transcripts completed successfully!")

if __name__ == "__main__":
    main()
