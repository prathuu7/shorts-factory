import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
CLIP_SRC = ROOT / "output" / "clip_10.mp4"
OUTRO_SRC = ROOT / "assets" / "outro_500_subs.mp4"
PREVIEW_OUT = ROOT / "output" / "preview_with_500_subs_outro.mp4"

def test_concat():
    print(f"Stitching {CLIP_SRC.name} + {OUTRO_SRC.name}...")
    cmd = [
        "ffmpeg", "-y",
        "-i", str(CLIP_SRC),
        "-i", str(OUTRO_SRC),
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v0];"
        "[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v1];"
        "[0:a]aformat=sample_rates=44100:channel_layouts=stereo[a0];"
        "[1:a]aformat=sample_rates=44100:channel_layouts=stereo[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k",
        str(PREVIEW_OUT)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Error:\n{res.stderr[-1000:]}")
        raise RuntimeError("Concat failed")
    
    size_mb = PREVIEW_OUT.stat().st_size / (1024 * 1024)
    print(f"Successfully created: {PREVIEW_OUT.name} ({size_mb:.2f} MB)")

if __name__ == "__main__":
    test_concat()
