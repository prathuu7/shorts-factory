import json
from pathlib import Path

def ts_to_ass(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def generate_crime_ass(words: list[dict], clip_start: float, clip_end: float, out_path: Path):
    # Filter words inside range and shift timestamps
    local_words = []
    for w in words:
        if w["end"] <= clip_start or w["start"] >= clip_end:
            continue
        local_words.append({
            "word": w["word"].strip().upper(),
            "start": max(0.0, w["start"] - clip_start),
            "end": max(0.0, w["end"] - clip_start)
        })
    
    # ASS Header
    # BGR format for ASS colors: &H00BBGGRR
    # Pure White = &H00FFFFFF
    # Deep Black outline = &H00000000
    # Gold Yellow = &H0000D7FF
    # Crime Red = &H001010FF
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Main,Arial,84,&H00FFFFFF,&H00000000,&H90000000,1,6,2,2,60,60,380

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    # Group words 2-3 at a time for fast pacing
    i = 0
    while i < len(local_words):
        group = local_words[i:i+3]
        if not group:
            break
        g_start = group[0]["start"]
        g_end = group[-1]["end"]
        
        # Build karaoke / active word highlight for each word in the group
        for cur_idx, active_word in enumerate(group):
            w_start = active_word["start"]
            w_end = active_word["end"]
            
            # Words in this group rendered together, highlighting the active word
            line_parts = []
            for j, w in enumerate(group):
                word_text = w["word"]
                if j == cur_idx:
                    # Highlight active word in Gold Yellow or Crime Red
                    if any(kw in word_text for kw in ["BODY", "KILL", "DEAD", "CAMERAS", "MURDER", "TRUCK", "LIE", "4K", "GUILTY"]):
                        line_parts.append(f"{{\\c&H002020FF\\fscx112\\fscy112}}{word_text}{{\\r}}")
                    else:
                        line_parts.append(f"{{\\c&H0000E5FF\\fscx108\\fscy108}}{word_text}{{\\r}}")
                else:
                    line_parts.append(f"{{\\c&H00FFFFFF}}{word_text}{{\\r}}")
            
            event_text = " ".join(line_parts)
            events.append(f"Dialogue: 0,{ts_to_ass(w_start)},{ts_to_ass(w_end)},Main,,0,0,0,,{event_text}")
        
        i += len(group)
        
    ass_content = header + "\n".join(events) + "\n"
    out_path.write_text(ass_content, encoding="utf-8")
    print(f"Generated ASS subtitles: {out_path.name} with {len(events)} cues")

if __name__ == "__main__":
    pass
