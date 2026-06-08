import cv2
import requests
import numpy as np
from ultralytics import YOLO
import face_recognition
import firebase_admin
from firebase_admin import credentials, db
from datetime import datetime
import time
import os
import threading
import base64
import queue
import geocoder

# ─────────────────────────────────────────────
# 1. SETTINGS & CONFIGURATION
# ─────────────────────────────────────────────
DATABASE_URL     = "https://esp32-threat-default-rtdb.asia-southeast1.firebasedatabase.app/"
FIREBASE_JSON    = "esp32-threat-firebase-adminsdk-fbsvc-986f789c00.json"
ESP32_STREAM_URL = "http://10.158.175.215:81/stream"
# ESP32_GPS_URL = "http://10.14.89.215/gps"
ESP32_BUZZER_URL = "http://10.158.175.215/buzzer"

ALERT_COOLDOWN   = 15
KNOWN_FACES_DIR  = "known_faces"
DETECT_EVERY_N   = 1

# YOLO Class IDs: 67=cell phone, 43=knife
TARGET_OBJECTS   = [67,43]

# ─────────────────────────────────────────────
# 2. PREPROCESSING HELPERS (color phone fix)
# ─────────────────────────────────────────────
def boost_saturation(frame: np.ndarray, scale: float = 1.4) -> np.ndarray:
    """
    Boost HSV saturation so colorful phones (green, red, etc.)
    become more visually distinct and closer to training data distribution.
    Only used for YOLO inference — display/alert frames are NOT affected.
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * scale, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def enhance_contrast(frame: np.ndarray) -> np.ndarray:
    """
    Apply CLAHE on the luminance channel to improve local contrast.
    Helps detect objects that blend into the background due to lighting.
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab[:, :, 0] = clahe.apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def preprocess_for_inference(frame: np.ndarray) -> np.ndarray:
    """Combine contrast + saturation boost before passing to YOLO."""
    return boost_saturation(enhance_contrast(frame), scale=1.4)


# def preprocess_for_inference(frame: np.ndarray) -> np.ndarray:
#     """Sharpen instead of saturation boost — better for phone screens."""
#     kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
#     sharpened = cv2.filter2D(frame, -1, kernel)
#     return enhance_contrast(sharpened)  # keep CLAHE, drop saturation boost

# ─────────────────────────────────────────────
# 3. FIREBASE & AI INITIALIZATION
# ─────────────────────────────────────────────
print("Connecting to Firebase...")
cred = credentials.Certificate(FIREBASE_JSON)
firebase_admin.initialize_app(cred, {'databaseURL': DATABASE_URL})

print("Loading YOLOv8 Model...")
model = YOLO('yolov8n.pt')

known_encodings, known_names = [], []

print("Scanning Known Faces Folder...")
os.makedirs(KNOWN_FACES_DIR, exist_ok=True)

for filename in os.listdir(KNOWN_FACES_DIR):
    if filename.lower().endswith((".jpg", ".jpeg", ".png")):
        img = face_recognition.load_image_file(os.path.join(KNOWN_FACES_DIR, filename))
        encs = face_recognition.face_encodings(img)
        if encs:
            known_encodings.append(encs[0])
            name = os.path.splitext(filename)[0].replace("_", " ").title()
            known_names.append(name)
            print(f"  Loaded: {name}")

# ─────────────────────────────────────────────
# 4. SHARED STATE
# ─────────────────────────────────────────────
latest_frame     = {"frame": None,  "lock": threading.Lock()}
detection_input  = {"frame": None,  "lock": threading.Lock()}
detection_output = {"overlays": [], "lock": threading.Lock()}

last_alert_times: dict[str, float] = {}
alert_times_lock = threading.Lock()
alert_queue: queue.Queue = queue.Queue()

# ─────────────────────────────────────────────
# 5. HELPER FUNCTIONS
# ─────────────────────────────────────────────
def should_alert(key: str) -> bool:
    """Return True and update timestamp if cooldown has elapsed for this key."""
    now = time.time()
    with alert_times_lock:
        if now - last_alert_times.get(key, 0) > ALERT_COOLDOWN:
            last_alert_times[key] = now
            return True
    return False


def encode_alert_image(frame: np.ndarray) -> str:
    """Resize + JPEG-encode a frame to a compact base64 string for Firebase."""
    small = cv2.resize(frame, (160, 120))
    _, buff = cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 35])
    return base64.b64encode(buff).decode('utf-8')

## gps
# def get_gps_data():
    # try:
    #     response = requests.get(ESP32_GPS_URL, timeout=2)
    #     return response.json()

    # except:
    #     return {
    #         "lat": "unknown",
    #         "lng": "unknown",
    #         "date": "unknown",
    #         "time": "unknown"
    #     }
    
def get_location():
    try:
        g = geocoder.ip('me')

        return {
            "lat": g.latlng[0],
            "lng": g.latlng[1],
            "date": datetime.now().strftime("%d/%m/%Y"),
            "time": datetime.now().strftime("%H:%M:%S")
        }

    except:
        return {
            "lat": "unknown",
            "lng": "unknown",
            "date": "unknown",
            "time": "unknown"
        }
    
## buzzer
def trigger_buzzer():
    try:
        requests.get(ESP32_BUZZER_URL, timeout=2)
    except Exception as e:
        print(f"[Buzzer] Failed: {e}")

# ─────────────────────────────────────────────
# 6. BACKGROUND THREADS
# ─────────────────────────────────────────────
def firebase_worker():
    """Dedicated thread — Firebase pushes never block the detection loop."""
    while True:
        payload = alert_queue.get()
        try:
            db.reference('Alerts').push(payload)
        except Exception as e:
            print(f"[Firebase] Push failed: {e}")


def fetch_frames():
    """
    Read MJPEG stream instead of making a new HTTP request per frame.
    Reconnects automatically on errors.
    """
    while True:
        try:
            resp = requests.get(ESP32_STREAM_URL, stream=True, timeout=10)
            buf  = b""
            for chunk in resp.iter_content(chunk_size=4096):
                buf += chunk
                start = buf.find(b'\xff\xd8')
                end   = buf.find(b'\xff\xd9')
                if start != -1 and end != -1:
                    jpg   = buf[start:end + 2]
                    buf   = buf[end + 2:]
                    frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        with latest_frame["lock"]:
                            latest_frame["frame"] = frame
        except Exception as e:
            print(f"[Stream] Error: {e} — reconnecting in 2s")
            time.sleep(2)


def detection_loop():
    frame_counter = 0

    while True:
        with detection_input["lock"]:
            frame = detection_input["frame"]
            detection_input["frame"] = None

        if frame is None:
            time.sleep(0.01)
            continue

        frame_counter += 1
        if frame_counter % DETECT_EVERY_N != 0:
            continue

        new_overlays = []

        try:
            # ── Preprocess for inference only (fixes colored phone detection) ──
            # Display frame and alert photos still use the original unmodified frame.
            inference_frame = preprocess_for_inference(frame)

            # imgsz=320 gives more detail than 160 — important for small/colorful objects
            results = model(inference_frame, verbose=False, imgsz=640, conf=0.15)

            for r in results:
                for box in r.boxes:
                    cls_id = int(box.cls[0])
                    conf   = float(box.conf[0])

                    # Phones: lower threshold (0.20) because colorful/unusual phones
                    # score lower confidence on a model trained mostly on dark phones.
                    # Knives and other items: standard 0.45 threshold.
                    threshold = 0.20 if cls_id == 67 else 0.45
                    if conf < threshold:
                        continue

                    x1, y1, x2, y2 = map(int, box.xyxy[0])

                    # ── A. Prohibited objects ──────────────────────────────
                    if cls_id in TARGET_OBJECTS:
                        obj_name = model.names[cls_id].upper()
                        new_overlays.append({
                            "type":   "object",
                            "name":   f"{obj_name} DETECTED",
                            "coords": (x1, y1, x2, y2),
                        })

                        if should_alert(f"obj_{cls_id}"):
                            gps = get_location()
                            # gps = get_gps_data()
                            trigger_buzzer()
                            alert_queue.put(
                            {
                                'name':   f"OBJECT: {obj_name}",
                                'status': 'PROHIBITED ITEM SPOTTED',

                                'date': gps['date'],
                                'time': gps['time'],

                                'latitude': gps['lat'],
                                'longitude': gps['lng'],

                                'maps':
                                    f"https://maps.google.com/?q={gps['lat']},{gps['lng']}",

                                'photo': encode_alert_image(frame),
                            })

                    # ── B. Person / face recognition ───────────────────────
                    elif cls_id == 0:
                        head_roi = frame[y1:y1 + int((y2 - y1) * 0.6), x1:x2]
                        if head_roi.size == 0:
                            continue

                        h, w   = head_roi.shape[:2]
                        scale  = 120.0 / h if h < 120 else 1.0
                        if scale != 1.0:
                            head_roi = cv2.resize(head_roi, (int(w * scale), 120))

                        rgb_head  = cv2.cvtColor(head_roi, cv2.COLOR_BGR2RGB)
                        face_locs = face_recognition.face_locations(rgb_head, model="hog")

                        if face_locs:
                            face_encs = face_recognition.face_encodings(rgb_head, face_locs)
                            for enc, loc in zip(face_encs, face_locs):
                                matches = face_recognition.compare_faces(
                                    known_encodings, enc, tolerance=0.55
                                )
                                if True in matches:
                                    name = known_names[matches.index(True)]
                                    top, right, bottom, left = loc
                                    fx1 = x1 + int(left   / scale)
                                    fy1 = y1 + int(top    / scale)
                                    fx2 = x1 + int(right  / scale)
                                    fy2 = y1 + int(bottom / scale)

                                    new_overlays.append({
                                        "type":   "wanted",
                                        "name":   name,
                                        "coords": (fx1, fy1, fx2, fy2),
                                    })

                                    if should_alert(f"face_{name}"):
                                        gps = get_location()
                                        # gps = get_gps_data()
                                        trigger_buzzer()

                                        alert_queue.put({
                                            'name':   name,
                                            'status': 'WANTED PERSON DETECTED',
                                            'date': gps['date'],
                                            'time': gps['time'],
                                            'latitude': gps['lat'],
                                            'longitude': gps['lng'],
                                            'maps': f"https://maps.google.com/?q={gps['lat']},{gps['lng']}",
                                            'photo':  encode_alert_image(frame),  # original frame
                                        })
                                else:
                                    new_overlays.append({
                                        "type":   "safe",
                                        "coords": (x1, y1, x2, y2),
                                    })

        except Exception as e:
            print(f"[Detection] Error: {e}")

        with detection_output["lock"]:
            detection_output["overlays"] = new_overlays

# ─────────────────────────────────────────────
# 7. START BACKGROUND THREADS
# ─────────────────────────────────────────────
threading.Thread(target=firebase_worker, daemon=True).start()
threading.Thread(target=fetch_frames,    daemon=True).start()
threading.Thread(target=detection_loop,  daemon=True).start()

# ─────────────────────────────────────────────
# 8. MAIN DISPLAY LOOP
# ─────────────────────────────────────────────
print("System Active. Press 'q' to quit.")
while True:
    with latest_frame["lock"]:
        frame = latest_frame["frame"]

    if frame is None:
        continue

    with detection_input["lock"]:
        if detection_input["frame"] is None:
            detection_input["frame"] = frame.copy()

    display = frame.copy()

    with detection_output["lock"]:
        overlays = list(detection_output["overlays"])

    for o in overlays:
        x1, y1, x2, y2 = o["coords"]
        L = 15

        if o["type"] == "wanted":
            cv2.rectangle(display, (x1, y1 - 25), (x2, y1), (0, 0, 255), -1)
            cv2.putText(display, f"WANTED: {o['name']}", (x1 + 5, y1 - 7),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            for (px, py), (qx, qy) in [
                ((x1, y1), (x1 + L, y1)), ((x1, y1), (x1, y1 + L)),
                ((x2, y2), (x2 - L, y2)), ((x2, y2), (x2, y2 - L)),
            ]:
                cv2.line(display, (px, py), (qx, qy), (0, 0, 255), 2)

        elif o["type"] == "object":
            cv2.rectangle(display, (x1, y1), (x2, y2), (255, 0, 255), 2)
            cv2.putText(display, o['name'], (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 255), 2)

        else:  # safe person
            cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 0), 2)

    cv2.imshow("Security Monitor", display)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()