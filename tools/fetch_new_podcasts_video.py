"""Download first 15 minutes (900s) of video for the newly targeted podcasts."""
import sys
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

PODCASTS = [
    ("efs3QRr8LWw", "https://www.youtube.com/watch?v=efs3QRr8LWw"),  # Edward Snowden
    ("6mD_rWTTLU0", "https://www.youtube.com/watch?v=6mD_rWTTLU0"),  # Saket Modi
    ("JiNHP5ZwiaI", "https://www.youtube.com/watch?v=JiNHP5ZwiaI"),  # Trishneet Arora
]

for ytid, url in PODCASTS:
    out_file = ROOT / "workdir" / f"{ytid}.mp4"
    if out_file.exists() and out_file.stat().st_size > 10000000:
        print(f"[SKIP] {ytid}.mp4 already exists ({out_file.stat().st_size / 1e6:.1f}MB)")
        continue

    print(f"\n[DOWNLOAD] First 15m video for {ytid}...")
    opts = {
        "format": "bv*[height<=720]+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(ROOT / "workdir" / f"{ytid}.%(ext)s"),
        "download_ranges": yt_dlp.utils.download_range_func(None, [(0, 900)]),
        "force_keyframes_at_cuts": False,
        "quiet": False,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    print(f"✓ Finished {ytid}.mp4")

print("\n✓ All podcast video slices downloaded!")
