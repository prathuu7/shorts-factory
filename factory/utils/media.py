"""Download podcasts from YouTube and transcribe with word-level timestamps."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..config import ROOT, WORK, cfg


def _cookie_opts() -> dict:
    """YouTube increasingly blocks anonymous downloads ('confirm you're not a
    bot'). Uses browser cookies if configured, else cookies.txt in project root."""
    browser = cfg.get("finder.cookies_from_browser")
    if browser:
        return {"cookiesfrombrowser": (browser,)}
    cookie_file = ROOT / "cookies.txt"
    if cookie_file.is_file():
        return {"cookiefile": str(cookie_file)}
    return {}


def _base_ydl_opts() -> dict:
    """Shared yt-dlp options: cookies + YouTube EJS JS-challenge solver via Deno."""
    return {
        "quiet": True,
        "no_warnings": True,
        "remote_components": ["ejs:github"],
        **_cookie_opts(),
    }


def download(url: str) -> tuple[Path, str, str]:
    """Download a YouTube video as mp4. Returns (path, title, channel_handle).
    The channel handle (e.g. '@joerogan') feeds the Manager's per-channel
    performance ranking."""
    import yt_dlp

    out_tmpl = str(WORK / "%(id)s.%(ext)s")
    opts = {
        **_base_ydl_opts(),
        "format": "bv*[height<=1080][vcodec^=avc1]+ba/bv*[height<=720]+ba/b[height<=720]/b",
        "merge_output_format": "mp4",
        "outtmpl": out_tmpl,
        # long podcast downloads WILL hit connection drops — be stubborn
        "retries": 15,
        "fragment_retries": 15,
        "socket_timeout": 30,
        "continuedl": True,                  # resume partial downloads
        "http_chunk_size": 10485760,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(WORK / f"{info['id']}.mp4")
        channel = info.get("uploader_id") or info.get("channel") or ""
        return path, info.get("title", info["id"]), channel


def _is_downloadable(watch_url: str) -> bool:
    """True if the video can actually be downloaded (not members-only / removed / gated)."""
    import yt_dlp
    opts = {**_base_ydl_opts(), "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(watch_url, download=False)
        return bool(info.get("formats"))
    except Exception:  # noqa: BLE001 - gated/unavailable videos raise here
        return False


def newest_downloadable(url: str, skip_urls=(), max_check: int = 12) -> str | None:
    """Newest PUBLIC/downloadable video from a channel or playlist, skipping
    members-only, unavailable, and already-processed (skip_urls) videos."""
    import yt_dlp
    skip = set(skip_urls or ())
    opts = {**_base_ydl_opts(), "extract_flat": True,
            "playlist_items": f"1-{max_check}", "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception:  # noqa: BLE001
        return None
    entries = info.get("entries")
    if not entries:                                   # single video URL
        w = info.get("webpage_url") or url
        return w if (w not in skip and _is_downloadable(w)) else None
    for e in entries:
        if not e or not e.get("id"):
            continue
        w = f"https://www.youtube.com/watch?v={e['id']}"
        if w in skip:
            continue
        if _is_downloadable(w):
            return w
    return None


def pick_next(sources, skip_urls=()) -> str | None:
    """Across a list of channel/playlist URLs, return the first fresh, downloadable
    video (rotates channels; skips already-processed ones)."""
    for src in sources or []:
        if not src:
            continue
        w = newest_downloadable(src, skip_urls=skip_urls)
        if w and w not in set(skip_urls or ()):
            return w
    return None


def extract_audio(video: Path) -> Path:
    """Pull a 16k mono wav for transcription."""
    audio = video.with_suffix(".wav")
    if audio.exists() and audio.stat().st_size > 1000:
        return audio
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video), "-ac", "1", "-ar", "16000",
         "-vn", str(audio)],
        check=True, capture_output=True,
    )
    return audio


def _audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def _patch_pyav_open() -> None:
    """Older faster-whisper passes metadata_errors='ignore' to av.open, removed in PyAV 17+."""
    import av
    if getattr(av.open, "_psf_patched", False):
        return
    orig_open = av.open

    def _safe_open(*args, **kwargs):
        try:
            return orig_open(*args, **kwargs)
        except TypeError as exc:
            if "metadata_errors" in str(exc) and "metadata_errors" in kwargs:
                kwargs = {k: v for k, v in kwargs.items() if k != "metadata_errors"}
                return orig_open(*args, **kwargs)
            raise

    _safe_open._psf_patched = True  # type: ignore[attr-defined]
    av.open = _safe_open


def transcribe(audio: Path, language: str | None = None) -> list[dict]:
    """Word-level transcript: [{start, end, text, words:[{start,end,word}]}]."""
    transcript_cache = audio.with_suffix(".transcript.json")
    if transcript_cache.exists():
        try:
            cached = json.loads(transcript_cache.read_text(encoding="utf-8"))
            if cached:
                return cached
        except Exception:
            pass

    _patch_pyav_open()
    from faster_whisper import WhisperModel

    model_name = cfg.get("finder.whisper_model", "base")
    language = language or cfg.get("finder.language")
    device = cfg.get("finder.whisper_device", "cpu")
    compute = "float16" if device == "cuda" else "int8"
    model = WhisperModel(model_name, device=device, compute_type=compute, cpu_threads=6)

    try:
        dur = _audio_duration(audio)
    except Exception:
        dur = 0.0

    max_mins = cfg.get("finder.max_transcribe_minutes", 60)
    if max_mins and dur > max_mins * 60:
        dur = float(max_mins * 60)

    chunk_size = 300  # 5-minute chunks to prevent NumPy ArrayMemoryError

    def run_one_chunk(chunk_path: Path, offset: float, vad: bool) -> list[dict]:
        segments, _ = model.transcribe(
            str(chunk_path), language=language, word_timestamps=True, vad_filter=vad,
        )
        chunk_out = []
        for seg in segments:
            words = [{"start": round(w.start + offset, 2), "end": round(w.end + offset, 2), "word": w.word}
                     for w in (seg.words or [])]
            chunk_out.append({"start": round(seg.start + offset, 2), "end": round(seg.end + offset, 2),
                              "text": seg.text.strip(), "words": words})
        return chunk_out

    out = []
    if dur <= chunk_size:
        out = run_one_chunk(audio, 0.0, vad=True)
        if not out:
            out = run_one_chunk(audio, 0.0, vad=False)
    else:
        starts = list(range(0, int(dur), chunk_size))
        for idx, start_sec in enumerate(starts):
            chunk_dur = min(chunk_size, dur - start_sec)
            if chunk_dur < 1.0:
                continue
            chunk_file = audio.with_suffix(f".chunk_{idx}.wav")
            subprocess.run([
                "ffmpeg", "-y", "-ss", str(start_sec), "-t", str(chunk_dur),
                "-i", str(audio), str(chunk_file)
            ], capture_output=True, check=True)
            try:
                chunk_res = run_one_chunk(chunk_file, float(start_sec), vad=True)
                if not chunk_res:
                    chunk_res = run_one_chunk(chunk_file, float(start_sec), vad=False)
                out.extend(chunk_res)
            finally:
                chunk_file.unlink(missing_ok=True)

    if out:
        try:
            transcript_cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return out
