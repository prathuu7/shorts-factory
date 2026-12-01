import subprocess
import glob
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

sources = sorted(glob.glob("workdir/courtroom/sources/*.mp4"))
print(f"Inspecting {len(sources)} source files:\n")

for f in sources:
    cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,duration', '-of', 'json', f]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
        st = data['streams'][0]
        w = int(st.get('width'))
        h = int(st.get('height'))
        dur = float(st.get('duration', 0))
        ar = w / h
        print(f"[{w:4d}x{h:4d}] (AR {ar:.2f}) {dur:6.1f}s | {f}")
    except Exception as e:
        print(f"Error reading {f}: {e}")
