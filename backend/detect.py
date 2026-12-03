import cv2
import os
import csv
import time
from collections import defaultdict, Counter
from datetime import datetime
from ultralytics import YOLO
from db import get_connection

# ==========================================
# 1. PATHS AND MODEL
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RTSP_URL = "rtsp://127.0.0.1:8554/vehicle"
OUTPUT_DIR = os.path.join(BASE_DIR, "../outputs")

os.makedirs(OUTPUT_DIR, exist_ok=True)

OUTPUT_VIDEO = os.path.join(OUTPUT_DIR, "vehicle_detection.mp4")
OUTPUT_CSV = os.path.join(OUTPUT_DIR, "vehicle_events.csv")

print("Loading YOLO model...")
model = YOLO("yolo11n.pt")

# ==========================================
# 2. VIDEO INPUT
# ==========================================

cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

if not cap.isOpened():
    raise SystemExit(f"Cannot open RTSP stream: {RTSP_URL}. Check MediaMTX and FFmpeg publisher.")

fps = cap.get(cv2.CAP_PROP_FPS)
total_frames = 0  # Live RTSP stream has no fixed frame count

if fps <= 0:
    fps = 25

WIDTH = 640
HEIGHT = 360
SKIP = 2

# Slow down the processed video slightly (0.7 = 70% speed)
SLOW_FACTOR = 0.70
output_fps = max(1, (fps / SKIP) * SLOW_FACTOR)

out = cv2.VideoWriter(
    OUTPUT_VIDEO,
    cv2.VideoWriter_fourcc(*"mp4v"),
    output_fps,
    (WIDTH, HEIGHT)
)

if not out.isOpened():
    cap.release()
    raise SystemExit("Cannot create output video")

# ==========================================
# 3. VEHICLE CLASSES
# ==========================================

vehicle_names = {
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck"
}

# OpenCV uses BGR colour format
BOX_COLORS = {
    "Red": (0, 0, 255),
    "Black": (70, 70, 70),
    "Blue": (255, 0, 0),
    "White": (255, 255, 255),
    "Unknown": (0, 255, 0)
}

# ==========================================
# 4. VEHICLE COLOUR DETECTION
# ==========================================

def get_vehicle_color(roi):

    if roi is None or roi.size == 0:
        return "Unknown"

    h_img, w_img = roi.shape[:2]

    # Ignore some background around the vehicle
    x1 = int(w_img * 0.15)
    x2 = int(w_img * 0.85)
    y1 = int(h_img * 0.20)
    y2 = int(h_img * 0.80)

    crop = roi[y1:y2, x1:x2]

    if crop.size == 0:
        crop = roi

    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

    h = hsv[:, :, 0]
    s = hsv[:, :, 1]
    v = hsv[:, :, 2]

    red_mask = (
        ((h <= 10) | (h >= 170))
        & (s > 80)
        & (v > 50)
    )

    blue_mask = (
        (h >= 95)
        & (h <= 135)
        & (s > 70)
        & (v > 45)
    )

    white_mask = (s < 45) & (v > 160)
    black_mask = v < 60

    scores = {
        "Red": int(cv2.countNonZero(
            red_mask.astype("uint8")
        )),
        "Blue": int(cv2.countNonZero(
            blue_mask.astype("uint8")
        )),
        "White": int(cv2.countNonZero(
            white_mask.astype("uint8")
        )),
        "Black": int(cv2.countNonZero(
            black_mask.astype("uint8")
        ))
    }

    total_pixels = crop.shape[0] * crop.shape[1]

    if total_pixels == 0:
        return "Unknown"

    best_color = max(scores, key=scores.get)
    confidence = scores[best_color] / total_pixels

    if confidence < 0.12:
        return "Unknown"

    return best_color


# ==========================================
# 5. TRACKING AND ANALYTICS
# ==========================================

seen_ids = set()
previous_positions = {}
crossed_ids = set()

color_votes = defaultdict(Counter)
vehicle_colors = {}

total_in = 0
total_out = 0

LINE_Y = HEIGHT // 2

frame_number = 0
processed = 0

start_time = time.time()

# PostgreSQL connection (video processing continues even if DB is unavailable)
db_connection = get_connection()
db_cursor = db_connection.cursor() if db_connection else None

# ==========================================
# 6. CSV FILE
# ==========================================

with open(OUTPUT_CSV, "w", newline="") as csvfile:

    writer = csv.writer(csvfile)

    writer.writerow([
        "Vehicle_ID",
        "Vehicle_Type",
        "Color",
        "Timestamp",
        "Direction"
    ])

    print("Live RTSP vehicle processing started...")
    print("RTSP Source:", RTSP_URL)
    print("Press Ctrl+C to stop.")

    # ======================================
    # 7. MAIN VIDEO LOOP
    # ======================================

    try:
        while True:

            ret, frame = cap.read()

            if not ret:
                break

            frame_number += 1

            if frame_number % SKIP != 0:
                continue

            frame = cv2.resize(frame, (WIDTH, HEIGHT))

            results = model.track(
                frame,
                persist=True,
                classes=[2, 3, 5, 7],
                tracker="bytetrack.yaml",
                imgsz=320,
                device="cpu",
                verbose=False
            )

            # Draw counting line
            cv2.line(
                frame,
                (0, LINE_Y),
                (WIDTH, LINE_Y),
                (0, 255, 255),
                2
            )

            boxes = results[0].boxes

            if boxes is not None and boxes.id is not None:

                ids = boxes.id.int().cpu().tolist()
                coords = boxes.xyxy.int().cpu().tolist()
                classes = boxes.cls.int().cpu().tolist()

                for vehicle_id, box, cls in zip(ids, coords, classes):

                    x1, y1, x2, y2 = box

                    x1 = max(0, min(WIDTH - 1, x1))
                    y1 = max(0, min(HEIGHT - 1, y1))
                    x2 = max(0, min(WIDTH, x2))
                    y2 = max(0, min(HEIGHT, y2))

                    if x2 <= x1 or y2 <= y1:
                        continue

                    vehicle_type = vehicle_names.get(cls, "Vehicle")

                    # Get vehicle crop before drawing overlays
                    roi = frame[y1:y2, x1:x2]

                    detected_color = get_vehicle_color(roi)

                    # Keep colour votes for each tracking ID
                    if detected_color != "Unknown":
                        color_votes[vehicle_id][detected_color] += 1

                    if color_votes[vehicle_id]:
                        stable_color = color_votes[vehicle_id].most_common(1)[0][0]
                    else:
                        stable_color = "Unknown"

                    vehicle_colors[vehicle_id] = stable_color

                    # Unique vehicle tracking
                    if vehicle_id not in seen_ids:
                        print(
                            f"Vehicle detected: ID={vehicle_id}, Type={vehicle_type}",
                            flush=True
                        )
                    seen_ids.add(vehicle_id)

                    # Calculate centre point
                    center_y = (y1 + y2) // 2

                    # Line crossing
                    if vehicle_id in previous_positions:

                        old_y = previous_positions[vehicle_id]

                        if vehicle_id not in crossed_ids:

                            direction = None

                            if old_y < LINE_Y and center_y >= LINE_Y:
                                direction = "OUT"
                                total_out += 1

                            elif old_y > LINE_Y and center_y <= LINE_Y:
                                direction = "IN"
                                total_in += 1

                            if direction is not None:

                                crossed_ids.add(vehicle_id)
                                print(
                                    f"LINE CROSSING: ID={vehicle_id}, "
                                    f"Direction={direction}, Color={stable_color}",
                                    flush=True
                                )

                                writer.writerow([
                                    vehicle_id,
                                    vehicle_type,
                                    stable_color,
                                    datetime.now().strftime(
                                        "%Y-%m-%d %H:%M:%S"
                                    ),
                                    direction
                                ])

                                csvfile.flush()

                                # Save the actual line-crossing event to PostgreSQL
                                if db_cursor is not None:
                                    try:
                                        event_timestamp = datetime.now()
                                        db_cursor.execute(
                                            """
                                            INSERT INTO vehicle_analytics
                                                (vehicle_id, color, timestamp, direction)
                                            VALUES (%s, %s, %s, %s)
                                            """,
                                            (
                                                vehicle_id,
                                                stable_color,
                                                event_timestamp,
                                                direction
                                            )
                                        )
                                        db_connection.commit()
                                        print(
                                            f"Database event saved: ID={vehicle_id}, "
                                            f"Color={stable_color}, Direction={direction}",
                                            flush=True
                                        )
                                    except Exception as db_error:
                                        db_connection.rollback()
                                        print(
                                            "Database insert failed:", db_error,
                                            flush=True
                                        )

                    previous_positions[vehicle_id] = center_y

                    # Get matching box colour
                    box_color = BOX_COLORS.get(
                        stable_color,
                        BOX_COLORS["Unknown"]
                    )

                    # Draw coloured bounding box
                    cv2.rectangle(
                        frame,
                        (x1, y1),
                        (x2, y2),
                        box_color,
                        3
                    )

                    # Vehicle label
                    label = (
                        f"ID:{vehicle_id} "
                        f"{vehicle_type} "
                        f"{stable_color}"
                    )

                    label_y = max(20, y1 - 7)

                    # Label background
                    cv2.rectangle(
                        frame,
                        (x1, max(0, y1 - 25)),
                        (min(WIDTH - 1, x1 + 190), y1),
                        box_color,
                        -1
                    )

                    # Use readable text
                    text_color = (
                        (255, 255, 255)
                        if stable_color in ["Black", "Red", "Blue"]
                        else (0, 0, 0)
                    )

                    cv2.putText(
                        frame,
                        label,
                        (x1 + 3, label_y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.43,
                        text_color,
                        1,
                        cv2.LINE_AA
                    )

            # ==================================
            # 8. LIVE ANALYTICS OVERLAY
            # ==================================

            # Recalculate colour counts from tracked vehicles
            color_counts = Counter(vehicle_colors.values())

            # Dashboard overlay
            cv2.rectangle(
                frame,
                (5, 5),
                (320, 155),
                (20, 20, 20),
                -1
            )

            cv2.putText(
                frame,
                f"Total Vehicles: {len(seen_ids)}",
                (12, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (0, 255, 0),
                1
            )

            cv2.putText(
                frame,
                f"IN: {total_in}   OUT: {total_out}",
                (12, 53),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (0, 255, 255),
                1
            )

            cv2.putText(
                frame,
                f"Red: {color_counts['Red']}",
                (12, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.43,
                BOX_COLORS["Red"],
                1
            )

            cv2.putText(
                frame,
                f"Black: {color_counts['Black']}",
                (12, 101),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.43,
                (200, 200, 200),
                1
            )

            cv2.putText(
                frame,
                f"Blue: {color_counts['Blue']}",
                (150, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.43,
                (255, 100, 0),
                1
            )

            cv2.putText(
                frame,
                f"White: {color_counts['White']}",
                (150, 101),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.43,
                (255, 255, 255),
                1
            )

            cv2.putText(
                frame,
                "INDIAN ROAD VEHICLE ANALYTICS",
                (12, 137),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.37,
                (0, 200, 255),
                1
            )

            # Write processed frame
            out.write(frame)

            processed += 1

            if processed % 10 == 0:
                print(
                    f"Processing OK | Frames={processed} | "
                    f"Tracked Vehicles={len(seen_ids)} | "
                    f"IN={total_in} | OUT={total_out}",
                    flush=True
                )

# ==========================================
# 9. RELEASE RESOURCES
# ==========================================

    except KeyboardInterrupt:
        print("\\nRTSP processing stopped by user.")

    finally:
        cap.release()
        out.release()

        if db_cursor is not None:
            db_cursor.close()

        if db_connection is not None:
            db_connection.close()
            print("PostgreSQL connection closed.")

elapsed = time.time() - start_time
final_color_counts = Counter(vehicle_colors.values())

print("\\n========== PROCESSING STOPPED ==========")
print("Total Vehicles:", len(seen_ids))
print("IN:", total_in)
print("OUT:", total_out)
print("Colour Counts:", dict(final_color_counts))
print("Time Taken:", round(elapsed, 2), "seconds")
print("Output Video:", OUTPUT_VIDEO)
print("CSV File:", OUTPUT_CSV)
print("========================================")
