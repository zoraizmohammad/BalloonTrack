from __future__ import annotations

import sys
import threading
import time
from typing import Protocol, TextIO


class CameraStatusSource(Protocol):
    def status(self) -> dict: ...


def format_camera_status(status: dict) -> str:
    camera = status.get("camera") or {}
    detector = status.get("detector") or {}
    state = status.get("visual_state") or "NO_CAMERA"
    parts = [
        f"frame={status.get('frame_id', 0)}",
        f"camera={camera.get('health', 'NO_CAMERA')}",
        f"detector={detector.get('health', 'MODEL_MISSING')}",
        f"visual={state}",
    ]
    target = status.get("target")
    if camera.get("health") == "OK" and isinstance(target, dict):
        measured = state == "TRACKING" and target.get("detected")
        if measured:
            x, y = target.get("x_px"), target.get("y_px")
        elif state == "PREDICTED":
            x, y = target.get("predicted_x_px"), target.get("predicted_y_px")
        else:
            x, y = None, None
        width = camera.get("frame_width_px")
        height = camera.get("frame_height_px")
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            kind = "measured" if measured else "predicted"
            parts.append(f"track={target.get('track_id')} {kind}_px=({x:.1f},{y:.1f})")
            if isinstance(width, (int, float)) and isinstance(height, (int, float)):
                parts.append(f"image_offset_px=({x - width / 2:+.1f},{y - height / 2:+.1f})")
    return " ".join(parts)


def watch_camera_status(
    runtime: CameraStatusSource, stop: threading.Event, stream: TextIO = sys.stdout
) -> None:
    last_frame = -1
    last_state: tuple[str, str, str, object] | None = None
    last_print_s = 0.0
    while not stop.wait(0.2):
        status = runtime.status()
        camera = status.get("camera") or {}
        detector = status.get("detector") or {}
        target = status.get("target") or {}
        state = (
            camera.get("health", "NO_CAMERA"),
            detector.get("health", "MODEL_MISSING"),
            status.get("visual_state", "NO_CAMERA"),
            target.get("track_id"),
        )
        frame = status.get("frame_id", 0)
        now_s = time.monotonic()
        if state != last_state or (frame != last_frame and now_s - last_print_s >= 1.0):
            print(format_camera_status(status), file=stream, flush=True)
            last_state = state
            last_frame = frame
            last_print_s = now_s
