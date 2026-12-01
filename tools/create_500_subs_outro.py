import asyncio
import subprocess
import sys
from pathlib import Path
import edge_tts

ROOT = Path(r"c:\Users\PRATHAM\OneDrive\Desktop\shorts factory")
ASSETS_DIR = ROOT / "assets"
WORKDIR = ROOT / "workdir"
OUT_OUTRO = ASSETS_DIR / "outro_500_subs.mp4"
FONT_FILE = "C\\:/Windows/Fonts/arialbd.ttf"

VOICEOVER_TEXT = "Full guide drops at 500 subscribers. Hit subscribe to unlock it!"
VOICE = "en-US-ChristopherNeural"

async def generate_voice(audio_path: Path):
    communicate = edge_tts.Communicate(VOICEOVER_TEXT, VOICE, rate="+15%")
    await communicate.save(str(audio_path))

def create_outro_clip():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    voice_path = WORKDIR / "outro_voice.mp3"
    
    # 1. Generate Voiceover
    print("Generating voiceover with edge-tts...")
    asyncio.run(generate_voice(voice_path))
    
    dur = 4.8
    print(f"Creating {dur}s animated outro...")

    # Build clean filter complex (no colons in text to prevent option parsing errors)
    vf = [
        "vignette=angle=PI/3.5",
        
        # Top Milestone Header Box
        "drawbox=x=80:y=340:w=920:h=120:color=black@0.75:t=fill",
        "drawbox=x=80:y=340:w=920:h=120:color=0xFFCC00@0.9:t=4",
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='ROAD TO 500 SUBSCRIBERS':fontsize=44:fontcolor=0xFFD700:x=(w-text_w)/2:y=375:shadowcolor=black@0.9:shadowx=2:shadowy=2",

        # Center Main Offer Card
        "drawbox=x=70:y=560:w=940:h=540:color=black@0.85:t=fill",
        "drawbox=x=70:y=560:w=940:h=540:color=0x3388FF@0.9:t=4",
        
        # Center Headline
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='EXCLUSIVE GUIDE':fontsize=44:fontcolor=0x88CCFF:x=(w-text_w)/2:y=620:shadowcolor=black@0.9:shadowx=2:shadowy=2",
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='DROPS AT 500 SUBS!':fontsize=62:fontcolor=white:x=(w-text_w)/2:y=700:shadowcolor=black@0.9:shadowx=3:shadowy=3",
        
        # Milestone Tracker Progress Meter
        "drawbox=x=120:y=840:w=840:h=36:color=white@0.2:t=fill",
        f"drawbox=x=120:y=840:w='630+35*t':h=36:color=0x00E5FF@0.95:t=fill",
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='GOAL - 500 SUBSCRIBERS':fontsize=28:fontcolor=0xCCCCCC:x=(w-text_w)/2:y=895",
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='UNLOCKS 100% FREE':fontsize=34:fontcolor=0xFFD700:x=(w-text_w)/2:y=950",

        # Big YouTube Red Subscribe Button at Bottom
        "drawbox=x=100:y=1260:w=880:h=150:color=0xEE1111@0.95:t=fill",
        "drawbox=x=100:y=1260:w=880:h=150:color=white@0.9:t=4",
        f"drawtext=fontfile='{FONT_FILE}':expansion=none:text='SUBSCRIBE NOW':fontsize=54:fontcolor=white:x=(w-text_w)/2:y=1305:shadowcolor=black@0.9:shadowx=2:shadowy=2"
    ]
    filter_chain = ",".join(vf)

    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x0d1117:s=1080x1920:r=30:d={dur}",
        "-i", str(voice_path),
        "-filter_complex", f"[0:v]{filter_chain}[v];[1:a]loudnorm=I=-12:TP=-1.5:LRA=11[a]",
        "-map", "[v]",
        "-map", "[a]",
        "-t", str(dur),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        str(OUT_OUTRO)
    ]

    print("Rendering outro clip with FFmpeg...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"FFmpeg error:\n{res.stderr}")
        raise RuntimeError("Failed to render outro clip")

    size_mb = OUT_OUTRO.stat().st_size / (1024 * 1024)
    print(f"✓ Outro successfully created: {OUT_OUTRO.name} ({size_mb:.2f} MB, {dur:.1f}s)")

if __name__ == "__main__":
    create_outro_clip()
