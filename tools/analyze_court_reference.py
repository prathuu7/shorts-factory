import os
import sys
import json
import subprocess

sys.stdout.reconfigure(encoding="utf-8")

ref1 = "workdir/reference/Wiu7kctWyXU.mp4"
ref2 = "workdir/reference/q8K7Y9kyglI.mp4"

os.makedirs("workdir/reference/frames", exist_ok=True)

def probe(video_path):
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=width,height,r_frame_rate,codec_name",
        "-of", "json", video_path
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(res.stdout)
    except Exception as e:
        return {"error": str(e)}

print("PROBE REF 1:", probe(ref1))
print("PROBE REF 2:", probe(ref2))

# Extract 5 sample frames at 2s, 5s, 10s, 15s, 20s
for i, t in enumerate([2, 5, 10, 15, 20]):
    frame_path = f"workdir/reference/frames/w_frame_{t}s.jpg"
    subprocess.run([
        "ffmpeg", "-y", "-ss", str(t), "-i", ref1,
        "-vframes", "1", "-q:v", "2", frame_path
    ], capture_output=True)
    print(f"Extracted {frame_path}: {os.path.exists(frame_path)}")
