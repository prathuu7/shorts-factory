import os
import sys
import json
from faster_whisper import WhisperModel

sys.stdout.reconfigure(encoding="utf-8")

input_video = "workdir/courtroom/clip_1080p.mp4"
print(f"Loading faster-whisper model...")
model = WhisperModel("base.en", device="cpu", compute_type="int8")

print("Transcribing with word timestamps...")
segments, info = model.transcribe(input_video, word_timestamps=True, vad_filter=True)

all_words = []
all_segments = []

for seg in segments:
    seg_data = {
        "start": seg.start,
        "end": seg.end,
        "text": seg.text.strip(),
        "words": []
    }
    if seg.words:
        for w in seg.words:
            w_info = {
                "word": w.word.strip(),
                "start": w.start,
                "end": w.end,
                "probability": w.probability
            }
            seg_data["words"].append(w_info)
            all_words.append(w_info)
    all_segments.append(seg_data)
    print(f"[{seg.start:06.2f} -> {seg.end:06.2f}] {seg.text.strip()}")

os.makedirs("workdir/courtroom", exist_ok=True)
with open("workdir/courtroom/transcript_words.json", "w", encoding="utf-8") as f:
    json.dump({"segments": all_segments, "words": all_words}, f, indent=2)

print(f"Saved {len(all_words)} words to workdir/courtroom/transcript_words.json")
