import cv2
import os

input_video = "workdir/courtroom/clip_1080p.mp4"
os.makedirs("workdir/courtroom/crop_tests", exist_ok=True)

cap = cv2.VideoCapture(input_video)
fps = cap.get(cv2.CAP_PROP_FPS)

# Target: 608x1080 -> scaled to 1080x1920

clips_spec = [
    {"name": "01_judge_question", "t": 23.0, "cx": 960},
    {"name": "02_webb_answer", "t": 30.5, "cx": 940},
    {"name": "03_cole_argue", "t": 39.5, "cx": 960}, # let's check where Cole is at 39.5s
    {"name": "04_webb_laugh", "t": 46.2, "cx": 940},
    {"name": "05_judge_verdict", "t": 64.5, "cx": 960},
    {"name": "06_judge_determined", "t": 73.0, "cx": 960},
    {"name": "07_verdict_reveal", "t": 92.0, "cx": 960},
    {"name": "08_webb_erupt", "t": 96.5, "cx": 940},
    {"name": "09_cole_detector", "t": 107.5, "cx": 960}
]

for spec in clips_spec:
    frame_idx = int(spec["t"] * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
    ret, frame = cap.read()
    if ret:
        h, w, _ = frame.shape
        crop_w = int(h * 9 / 16) # 607 -> 608
        if crop_w % 2 != 0: crop_w += 1
        
        # calculate x1, x2 centered at cx
        cx = spec["cx"]
        x1 = max(0, min(w - crop_w, cx - crop_w // 2))
        x2 = x1 + crop_w
        
        cropped = frame[:, x1:x2]
        resized = cv2.resize(cropped, (1080, 1920), interpolation=cv2.INTER_LANCZOS4)
        out_path = f"workdir/courtroom/crop_tests/{spec['name']}.jpg"
        cv2.imwrite(out_path, resized)
        print(f"Saved {out_path} with cx={cx}")

cap.release()
print("Crop tests complete.")
