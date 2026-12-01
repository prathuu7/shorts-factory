"""Extend ktKhpQz1jNI.transcript.json from 600s to 1500s using faster-whisper.
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from faster_whisper import WhisperModel
from factory.utils import hinglish

audio_path = ROOT / "workdir" / "ktKhpQz1jNI.wav"
tpath = ROOT / "workdir" / "ktKhpQz1jNI.transcript.json"

existing = json.load(open(tpath, encoding="utf-8"))
print(f"Existing transcript segments: {len(existing)}, end time: {existing[-1]['end']:.1f}s")

model = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=6)

# Transcribe 600s to 1500s in two 450s chunks
chunks = [(600, 450), (1050, 450)]
new_segs = []

for start_sec, dur in chunks:
    chunk_file = ROOT / "workdir" / f"temp_mythpat_{start_sec}.wav"
    subprocess.run([
        "ffmpeg", "-y", "-ss", str(start_sec), "-t", str(dur),
        "-i", str(audio_path), str(chunk_file)
    ], capture_output=True, check=True)
    try:
        segments, _ = model.transcribe(str(chunk_file), language="hi", word_timestamps=True, vad_filter=True)
        for seg in segments:
            text = hinglish.to_hinglish(seg.text.strip())
            words = [{"start": round(w.start + start_sec, 2), "end": round(w.end + start_sec, 2), "word": hinglish.to_hinglish(w.word)}
                     for w in (seg.words or [])]
            new_segs.append({"start": round(seg.start + start_sec, 2), "end": round(seg.end + start_sec, 2), "text": text, "words": words})
        print(f"Chunk {start_sec}s - {start_sec + dur}s: found {len(new_segs)} segments")
    finally:
        chunk_file.unlink(missing_ok=True)

combined = existing + new_segs
with open(tpath, "w", encoding="utf-8") as f:
    json.dump(combined, f, indent=2, ensure_ascii=False)

print(f"Updated ktKhpQz1jNI.transcript.json: total segments {len(combined)}, end time: {combined[-1]['end']:.1f}s")
