import cv2
import json
import os

input_video = "workdir/courtroom/clip_1080p.mp4"
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

cap = cv2.VideoCapture(input_video)
fps = cap.get(cv2.CAP_PROP_FPS)
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

shots = []
prev_frame = None

# Sample every 5 frames
sample_step = 5
frame_idx = 0

print(f"Analyzing {total_frames} frames ({total_frames/fps:.1f}s)...")

current_shot = {"start_sec": 0.0, "end_sec": 0.0, "face_x": 960, "face_y": 400}
last_face_x = 960

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break
    
    t_sec = frame_idx / fps
    
    if frame_idx % sample_step == 0:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Check scene cut
        if prev_frame is not None:
            diff = cv2.absdiff(gray, prev_frame)
            mean_diff = diff.mean()
            if mean_diff > 35.0: # Scene cut detected!
                current_shot["end_sec"] = t_sec
                shots.append(current_shot)
                
                # Detect face in new shot
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(100, 100))
                if len(faces) > 0:
                    # Pick largest face
                    faces = sorted(faces, key=lambda f: f[2]*f[3], reverse=True)
                    fx, fy, fw, fh = faces[0]
                    last_face_x = int(fx + fw/2)
                    face_y = int(fy + fh/2)
                else:
                    last_face_x = 960
                    face_y = 400
                
                current_shot = {"start_sec": t_sec, "end_sec": t_sec, "face_x": last_face_x, "face_y": face_y}
        
        prev_frame = gray
    frame_idx += 1

current_shot["end_sec"] = total_frames / fps
shots.append(current_shot)
cap.release()

print(f"Detected {len(shots)} scene cuts/shots:")
for i, s in enumerate(shots[:20]):
    print(f"Shot {i+1}: {s['start_sec']:05.2f}s -> {s['end_sec']:05.2f}s | Face X: {s['face_x']}")

with open("workdir/courtroom/shots.json", "w", encoding="utf-8") as f:
    json.dump(shots, f, indent=2)
