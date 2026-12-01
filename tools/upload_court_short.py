import sys
import os
from pathlib import Path

sys.stdout.reconfigure(line_buffering=True, encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from factory.agents.uploader import YOUTUBE_SCOPES
from factory.config import cfg

video_file = ROOT / "output" / "courtroom" / "court_unfiltered_boosted.mp4"
if not video_file.exists():
    video_file = ROOT / "output" / "courtroom" / "court_unfiltered_test.mp4"

print(f"Preparing upload of: {video_file}", flush=True)

token_path = ROOT / "youtube_token.json"
secrets = cfg.env("YOUTUBE_CLIENT_SECRETS", "client_secret.json")

creds = None
if token_path.exists():
    try:
        creds = Credentials.from_authorized_user_file(str(token_path))
    except Exception:
        creds = None

if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
        try:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
            token_path.write_text(creds.to_json())
            print("Successfully refreshed existing token!", flush=True)
        except Exception as e:
            print(f"Token refresh failed: {e}. Initiating interactive login...", flush=True)
            creds = None

if not creds:
    print(f"Loading client secrets from: {secrets}", flush=True)
    flow = InstalledAppFlow.from_client_secrets_file(secrets, YOUTUBE_SCOPES)
    print("Opening browser for authorization...", flush=True)
    # run_local_server will launch the browser automatically
    creds = flow.run_local_server(port=0)
    token_path.write_text(creds.to_json())
    print("New token saved to youtube_token.json!", flush=True)

yt = build("youtube", "v3", credentials=creds)

title = "He Claimed They Were NEVER Intimate... Then The DNA Test Came 😱 #Shorts"
description = """Webb v. Cole: Man claims they were never intimate, but the DNA test reveals the shocking truth in court!

#courtunfiltered #courtroom #drama #paternitycourt #shorts #viral"""

tags = ["courtroom", "court unfiltered", "paternity court", "drama", "shorts", "viral", "dna test", "judge"]

body = {
    "snippet": {
        "title": title[:95],
        "description": description,
        "tags": tags,
        "categoryId": "24"
    },
    "status": {
        "privacyStatus": "unlisted", # Unlisted so user can test sound immediately
        "selfDeclaredMadeForKids": False
    }
}

media = MediaFileUpload(
    str(video_file),
    mimetype="video/mp4",
    resumable=True,
    chunksize=1024*1024*4
)

print("Uploading to YouTube...", flush=True)
req = yt.videos().insert(part="snippet,status", body=body, media_body=media)

resp = None
while resp is None:
    status, resp = req.next_chunk()
    if status:
        print(f"Uploaded {int(status.progress() * 100)}%...", flush=True)

vid_id = resp["id"]
yt_url = f"https://youtube.com/shorts/{vid_id}"
print(f"\n==========================================", flush=True)
print(f"SUCCESS! Uploaded to YouTube:", flush=True)
print(f"Video ID: {vid_id}", flush=True)
print(f"Direct Link: {yt_url}", flush=True)
print(f"Privacy: Unlisted", flush=True)
print(f"==========================================", flush=True)
