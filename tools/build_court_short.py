import os
import sys
import json
import subprocess
import cv2
from faster_whisper import WhisperModel

sys.stdout.reconfigure(encoding="utf-8")

os.makedirs("workdir/courtroom/parts", exist_ok=True)
os.makedirs("output/courtroom", exist_ok=True)

raw_video = "workdir/courtroom/clip_1080p.mp4"

# Define the 6 dramatic cuts and their speaker framing cx
# Input video resolution is 1920x1080. 9:16 crop width is 608.
segments = [
    # 1. Judge asks & Webb answers "considering I didn't have sex with her"
    {"start": 21.20, "end": 28.20, "cx": 960, "name": "01_judge_q"},
    {"start": 28.20, "end": 32.80, "cx": 940, "name": "02_webb_ans"},
    # 2. Judge reacts in shock while Cole argues: "You did too sleep with me, and you know that!"
    {"start": 38.30, "end": 41.50, "cx": 960, "name": "03_cole_argue"},
    # 3. Webb: "And I'm gonna laugh at you!"
    {"start": 45.40, "end": 47.00, "cx": 940, "name": "04_webb_laugh"},
    # 4. Judge: "In the case of Webb versus Cole,"
    {"start": 63.30, "end": 66.30, "cx": 960, "name": "05_judge_setup"},
    # 5. Judge: "...it has been determined by this court,"
    {"start": 71.70, "end": 74.40, "cx": 960, "name": "06_judge_drumroll"},
    # 6. Judge: "Mr. Webb, you are not her father!"
    {"start": 88.40, "end": 95.30, "cx": 960, "name": "07_verdict_read"},
    # 7. Webb eruption: "Oh! Oh! Yeah! Mental hospital!"
    {"start": 95.30, "end": 101.50, "cx": 950, "name": "08_webb_erupt"},
    # 8. Judge: "Stop! We don't clown in this courtroom!"
    {"start": 101.50, "end": 106.00, "cx": 960, "name": "09_judge_stop"},
    # 9. Cole: "But I want a lie detector!"
    {"start": 106.00, "end": 108.40, "cx": 960, "name": "10_cole_detector"}
]

print("--- Step 1: Cropping and cutting segments to 1080x1920 ---")
part_files = []

for i, seg in enumerate(segments):
    duration = seg["end"] - seg["start"]
    out_part = f"workdir/courtroom/parts/part_{i:02d}_{seg['name']}.mp4"
    
    # Calculate crop x: width=608, height=1080
    cx = seg["cx"]
    crop_w = 608
    crop_h = 1080
    x1 = max(0, min(1920 - crop_w, cx - crop_w // 2))
    
    # FFmpeg command: crop, scale to 1080x1920, color enhancement (slight contrast + saturation boost like Court Unfiltered)
    vf = f"crop={crop_w}:{crop_h}:{x1}:0,scale=1080:1920:flags=lanczos,eq=contrast=1.08:saturation=1.12"
    
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{seg['start']:.2f}",
        "-t", f"{duration:.2f}",
        "-i", raw_video,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-avoid_negative_ts", "make_zero",
        out_part
    ]
    
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Error encoding {out_part}: {res.stderr}")
        sys.exit(1)
    
    part_files.append(out_part)
    print(f"Rendered segment {i+1}/{len(segments)}: {seg['name']} ({duration:.1f}s)")

# Concatenate all parts
concat_list_file = "workdir/courtroom/parts/concat_list.txt"
with open(concat_list_file, "w", encoding="utf-8") as f:
    for pf in part_files:
        f.write(f"file '{os.path.abspath(pf).replace(chr(92), '/')}'\n")

spliced_video = "workdir/courtroom/spliced_rough.mp4"
print("--- Step 2: Concatenating segments into unified 9:16 short ---")
cmd_concat = [
    "ffmpeg", "-y",
    "-f", "concat", "-safe", "0",
    "-i", concat_list_file,
    "-c", "copy",
    spliced_video
]
subprocess.run(cmd_concat, capture_output=True, check=True)
print(f"Spliced video created: {spliced_video}")

# Step 3: Transcribe spliced video with faster-whisper for 100% word synchronization
print("--- Step 3: Generating word-level timestamps on spliced audio ---")
model = WhisperModel("base.en", device="cpu", compute_type="int8")
segments_gen, _ = model.transcribe(spliced_video, word_timestamps=True, vad_filter=True)

words_list = []
for s in segments_gen:
    if s.words:
        for w in s.words:
            clean_word = w.word.strip().upper()
            if clean_word and clean_word not in [".", ",", "!", "?", "-", '"']:
                words_list.append({
                    "word": clean_word,
                    "start": w.start,
                    "end": w.end
                })

print(f"Extracted {len(words_list)} words for subtitles.")

# Step 4: Build ASS subtitle file with 1-word pop-in styling
ass_path = "workdir/courtroom/court_unfiltered.ass"

def format_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h:01d}:{m:02d}:{s:02d}.{cs:02d}"

ass_content = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CourtPop,Arial Black,94,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,0,2,40,40,850,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# Court Unfiltered rules:
# 1 word per line, flashing exactly with word duration.
# If word duration is too short (< 0.12s), extend slightly so it doesn't flicker invisibly.
for i, w in enumerate(words_list):
    w_start = w["start"]
    # End is min(w['end'], next word start - 0.02)
    if i + 1 < len(words_list):
        next_start = words_list[i+1]["start"]
        w_end = min(max(w["end"], w_start + 0.15), next_start)
    else:
        w_end = max(w["end"], w_start + 0.25)
    
    t_start = format_ass_time(w_start)
    t_end = format_ass_time(w_end)
    word_text = w["word"].replace("{", "").replace("}", "")
    
    ass_content += f"Dialogue: 0,{t_start},{t_end},CourtPop,,0,0,0,,{word_text}\n"

with open(ass_path, "w", encoding="utf-8") as f:
    f.write(ass_content)

print(f"Generated ASS subtitle file: {ass_path}")

# Step 5: Final Render with burned-in ASS subtitles
final_output = "output/courtroom/court_unfiltered_test.mp4"
print("--- Step 5: Burning subtitles and rendering final MP4 ---")

# Escaped path for FFmpeg filter on Windows
# In FFmpeg ass filter, backslashes and colons must be escaped
escaped_ass = os.path.abspath(ass_path).replace("\\", "/").replace(":", "\\:")

cmd_burn = [
    "ffmpeg", "-y",
    "-i", spliced_video,
    "-vf", f"ass='{escaped_ass}'",
    "-c:v", "libx264", "-preset", "slow", "-crf", "17",
    "-c:a", "copy",
    final_output
]

res = subprocess.run(cmd_burn, capture_output=True, text=True)
if res.returncode != 0:
    print(f"FFmpeg burn error: {res.stderr}")
    sys.exit(1)

print(f"\n==========================================")
print(f"SUCCESS! Court Unfiltered Short generated:")
print(f"Output File: {final_output}")
print(f"File Size: {os.path.getsize(final_output) / 1024 / 1024:.2f} MB")
print(f"==========================================")
