#!/usr/bin/env python3
"""Live preview an OpenCV camera for LeRobot recording setup."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Preview a camera and save optional snapshots.")
    parser.add_argument("--camera", type=int, default=2, help="OpenCV camera index. Default: 2.")
    parser.add_argument("--width", type=int, default=640, help="Requested frame width. Default: 640.")
    parser.add_argument("--height", type=int, default=480, help="Requested frame height. Default: 480.")
    parser.add_argument("--fps", type=int, default=5, help="Requested FPS. Default: 5.")
    parser.add_argument(
        "--save-dir",
        type=Path,
        default=Path("/tmp/lerobot_camera_preview"),
        help="Directory for snapshots saved with the 's' key.",
    )
    parser.add_argument("--no-grid", action="store_true", help="Disable guide lines.")
    return parser.parse_args()


def draw_guides(frame):
    h, w = frame.shape[:2]
    color = (0, 255, 0)
    thin = 1

    # Rule-of-thirds guides.
    for x in (w // 3, 2 * w // 3):
        cv2.line(frame, (x, 0), (x, h), color, thin)
    for y in (h // 3, 2 * h // 3):
        cv2.line(frame, (0, y), (w, y), color, thin)

    # Center crosshair.
    cx, cy = w // 2, h // 2
    cv2.line(frame, (cx - 30, cy), (cx + 30, cy), (0, 0, 255), 2)
    cv2.line(frame, (cx, cy - 30), (cx, cy + 30), (0, 0, 255), 2)

    # A loose central work-area box.
    margin_x, margin_y = int(w * 0.18), int(h * 0.18)
    cv2.rectangle(frame, (margin_x, margin_y), (w - margin_x, h - margin_y), (255, 160, 0), 2)


def main() -> None:
    args = parse_args()
    args.save_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(args.camera, cv2.CAP_AVFOUNDATION)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)

    if not cap.isOpened():
        raise SystemExit(f"Could not open camera {args.camera}.")

    print("Camera preview started.")
    print("Keys: q/ESC = quit, s = save snapshot")
    print(f"Snapshots: {args.save_dir}")

    saved = 0
    window_name = f"Camera {args.camera} preview"

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            print("Camera read failed; retrying...")
            time.sleep(0.2)
            continue

        if not args.no_grid:
            draw_guides(frame)

        cv2.putText(
            frame,
            f"camera={args.camera}  {frame.shape[1]}x{frame.shape[0]}  q/ESC quit  s save",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        cv2.imshow(window_name, frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q")):
            break
        if key == ord("s"):
            saved += 1
            path = args.save_dir / f"camera_{args.camera}_snapshot_{saved:03d}.png"
            cv2.imwrite(str(path), frame)
            print(f"Saved {path}")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
