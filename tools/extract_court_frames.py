import cv2
import json
import os

input_video = "workdir/courtroom/clip_1080p.mp4"
os.makedirs("workdir/courtroom/frames", exist_ok=True)

cap = cv2.VideoCapture(input_video)
fps = cap.get(cv2.CAP_PROP_FPS)

# Sample timestamps:
# 22s: Judge asking question
# 29s: Webb answering
# 39s: Cole arguing
# 46s: Webb smiling/laughing
# 64s: Judge reading results
# 90s: Judge: "You are not her father"
# 96s: Webb celebration
# 107s: Cole crying / "I want a lie detector"

timestamps = [22, 29, 39, 46, 64, 91, 96, 107]

for t in timestamps:
    frame_idx = int(t * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    if ret:
        out_path = f"workdir/courtroom/frames/frame_{t}s.jpg"
        cv2.imwrite(out_path, frame)
        print(f"Saved {out_path} ({frame.shape[1]}x{frame.shape[0]})")

cap.release()
print("All sample frames extracted successfully.")
