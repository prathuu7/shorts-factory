import json
import sys
import time
from pathlib import Path
from faster_whisper import WhisperModel

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
WORKDIR = ROOT / "workdir" / "interrogations"

def transcribe(video_path: Path, output_json: Path):
    print(f"Transcribing {video_path.name}...")
    t0 = time.time()
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(video_path), word_timestamps=True, language="en")
    
    results = []
    for seg in segments:
        words = []
        if seg.words:
            for w in seg.words:
                words.append({
                    "word": w.word,
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "probability": round(w.probability, 3)
                })
        results.append({
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
            "words": words
        })
    
    output_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved {output_json.name} ({len(results)} segments) in {time.time()-t0:.1f}s")

if __name__ == "__main__":
    transcribe(WORKDIR / "ae_room.mp4", WORKDIR / "ae_room.transcript.json")
