import os
import cv2
import uuid
import subprocess
import numpy as np
import imageio_ffmpeg

from nanodet import NanoDet


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "object_detection_nanodet_2022nov.onnx"
)

OUTPUT_DIR = os.path.join(BASE_DIR, "generated_videos")

os.makedirs(OUTPUT_DIR, exist_ok=True)

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(f"NanoDet model not found: {MODEL_PATH}")

MODEL = NanoDet(
    MODEL_PATH,
    prob_threshold=0.35,
    iou_threshold=0.6
)


def prepare_frame(frame):
    target_size = 416

    height, width = frame.shape[:2]

    scale = min(target_size / width, target_size / height)

    new_width = int(width * scale)
    new_height = int(height * scale)

    resized = cv2.resize(
        frame,
        (new_width, new_height),
        interpolation=cv2.INTER_AREA
    )

    canvas = np.zeros(
        (target_size, target_size, 3),
        dtype=np.uint8
    )

    x_offset = (target_size - new_width) // 2
    y_offset = (target_size - new_height) // 2

    canvas[
        y_offset:y_offset + new_height,
        x_offset:x_offset + new_width
    ] = resized

    return canvas, scale, x_offset, y_offset


def analyze_video(video_path):

    if not os.path.exists(video_path):
        raise FileNotFoundError("Video file not found")

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        cap.release()
        raise ValueError("Unable to open video")

    output_filename = f"foodverse_{uuid.uuid4().hex}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    temp_avi_path = os.path.join(
        OUTPUT_DIR,
        f"temp_{uuid.uuid4().hex}.avi"
    )

    writer = None

    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if fps <= 0:
            fps = 25.0

        if width <= 0 or height <= 0:
            raise ValueError("Invalid video dimensions")

        duration = total_frames / fps

        fourcc = cv2.VideoWriter_fourcc(*"MJPG")

        writer = cv2.VideoWriter(
            temp_avi_path,
            fourcc,
            fps,
            (width, height)
        )

        if not writer.isOpened():
            raise ValueError("Could not create temporary video")

        interval = max(int(fps * 2), 1)

        frames_checked = 0
        frames_with_people = 0
        person_detections = 0

        brightness_values = []
        current_boxes = []

        frame_number = 0

        while True:

            success, frame = cap.read()

            if not success:
                break

            if frame_number % interval == 0:

                gray = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2GRAY
                )

                brightness_values.append(float(gray.mean()))

                prepared, scale, x_offset, y_offset = prepare_frame(frame)

                rgb_frame = cv2.cvtColor(
                    prepared,
                    cv2.COLOR_BGR2RGB
                )

                detections = MODEL.infer(rgb_frame)

                frames_checked += 1
                current_boxes = []

                people_in_frame = 0

                if detections is not None and len(detections) > 0:

                    for detection in detections:

                        confidence = float(detection[4])
                        class_id = int(detection[5])

                        if class_id != 0 or confidence < 0.35:
                            continue

                        x1, y1, x2, y2 = detection[:4]

                        x1 = int((x1 - x_offset) / scale)
                        y1 = int((y1 - y_offset) / scale)
                        x2 = int((x2 - x_offset) / scale)
                        y2 = int((y2 - y_offset) / scale)

                        x1 = max(0, min(x1, width - 1))
                        y1 = max(0, min(y1, height - 1))
                        x2 = max(0, min(x2, width - 1))
                        y2 = max(0, min(y2, height - 1))

                        if x2 <= x1 or y2 <= y1:
                            continue

                        current_boxes.append(
                            (x1, y1, x2, y2, confidence)
                        )

                        people_in_frame += 1

                person_detections += people_in_frame

                if people_in_frame > 0:
                    frames_with_people += 1

            for x1, y1, x2, y2, confidence in current_boxes:

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2
                )

                label = f"Person {confidence:.2f}"

                cv2.putText(
                    frame,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

            writer.write(frame)

            frame_number += 1

        writer.release()
        writer = None

        cap.release()

        # Convert annotated video to browser-compatible H.264 MP4.
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

        command = [
            ffmpeg_exe,
            "-y",
            "-i", temp_avi_path,
            "-i", video_path,
            "-map", "0:v:0",
            "-map", "1:a?",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-movflags", "+faststart",
            "-shortest",
            output_path
        ]

        conversion = subprocess.run(
            command,
            capture_output=True,
            text=True
        )

        if conversion.returncode != 0:
            raise RuntimeError(
                "Video conversion failed: " + conversion.stderr[-2000:]
            )

        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise RuntimeError("Converted video was not created")

        average_brightness = (
            sum(brightness_values) / len(brightness_values)
            if brightness_values else 0
        )

        return {
            "video_duration_seconds": round(duration, 2),
            "total_frames": total_frames,
            "frames_checked": frames_checked,
            "average_brightness": round(average_brightness, 2),
            "person_detections": person_detections,
            "frames_with_people": frames_with_people,
            "analysis_type": "OpenCV DNN NanoDet ONNX Person Detection",
            "person_detection_status": "Available",
            "hygiene_status": "Not assessed",
            "annotated_video_filename": output_filename,
            "annotated_video_path": output_path,
            "video_codec": "H.264",
            "message": (
                "Video processed with NanoDet ONNX. "
                "Green boxes identify detected people. "
                "Gloves, hair caps and hygiene practices are not assessed."
            )
        }

    except Exception:

        if os.path.exists(output_path):
            os.remove(output_path)

        raise

    finally:

        cap.release()

        if writer is not None:
            writer.release()

        if os.path.exists(temp_avi_path):
            os.remove(temp_avi_path)