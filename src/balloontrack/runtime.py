from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import threading
import time

import cv2
import numpy as np

from balloontrack.config import DetectorConfig
from balloontrack.perception import detect_dark_balloon
from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedFrame, SimulatedScene, depth_preview
from balloontrack.tracking import ImageTracker


class Runtime:
    def __init__(self, mode: str = "simulation", data_dir: Path = Path("data"), replay_id: str | None = None, seed: int = 7) -> None:
        if mode not in ("simulation", "replay", "hardware"):
            raise ValueError("unknown mode")
        if mode == "hardware":
            raise RuntimeError("hardware mode is blocked until a reviewed profile, calibrated geometry, controller transport and physical checks exist")
        self.mode = mode
        self.store = SessionStore(data_dir)
        self.scene = SimulatedScene(seed) if mode == "simulation" else None
        self.replay = self.store.replay_frames(replay_id or "") if mode == "replay" else None
        self.config = DetectorConfig()
        self.tracker = ImageTracker()
        self.lock = threading.Lock()
        self.shutdown = threading.Event()
        self.thread: threading.Thread | None = None
        self.frame_id = 0
        self.status_data: dict = self._initial_status()
        self.previews: dict[str, bytes] = {}
        self.virtual_yaw_deg = 0.0
        self.virtual_pitch_deg = 0.0
        self.controller_state = "TRACK_ONLY" if mode == "simulation" else "DISARMED"
        self.replay_index = 0
        self.start_ns = time.monotonic_ns()

    def _initial_status(self) -> dict:
        return {
            "mode": self.mode, "running": False, "frame_id": 0, "monotonic_ms": 0,
            "target": None, "depth": {"valid": False, "range_m": None},
            "controller": {"state": "DISARMED", "yaw_deg": None, "pitch_deg": None, "button_pressed": False, "feedback_available": False},
            "blockers": ["Physical motion and stock-toy outputs are disabled", "Metric registration is uncalibrated"],
            "rates": {"color_hz": 0.0, "depth_hz": 0.0, "processed_hz": 0.0},
        }

    def start(self) -> None:
        if self.thread is not None:
            return
        self.shutdown.clear()
        self.thread = threading.Thread(target=self._run, name="balloontrack-runtime", daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.shutdown.set()
        if self.thread is not None:
            self.thread.join(timeout=3)
            self.thread = None
        if self.store.active_id is not None:
            self.store.stop()

    def _run(self) -> None:
        next_tick = time.monotonic()
        while not self.shutdown.is_set():
            if self.mode == "simulation":
                frame = self.scene.frame(self.frame_id + 1, (time.monotonic_ns() - self.start_ns) / 1e9)
            else:
                if self.replay_index >= len(self.replay):
                    break
                frame = self.replay[self.replay_index]
                self.replay_index += 1
            self.process(frame)
            next_tick += 1 / 15
            self.shutdown.wait(max(0, next_tick - time.monotonic()))

    def process(self, frame: SimulatedFrame) -> dict:
        receipt_ns = time.monotonic_ns()
        with self.lock:
            config = self.config
        result = detect_dark_balloon(frame.color_bgr, config)
        estimate = self.tracker.update(result.target, frame.time_s, config.prediction_ms)
        target = None
        if result.target is not None:
            target = {
                "detected": True, "x_px": result.target.x_px, "y_px": result.target.y_px,
                "predicted_x_px": estimate.predicted_x_px if estimate else None,
                "predicted_y_px": estimate.predicted_y_px if estimate else None,
                "uncertainty_px": estimate.uncertainty_px if estimate else None,
                "track_state": estimate.state if estimate else "lost",
            }
        color = frame.color_bgr.copy()
        if result.target is not None:
            cv2.circle(color, (round(result.target.x_px), round(result.target.y_px)), 5, (0, 208, 255), 2)
        if estimate is not None:
            cv2.drawMarker(color, (round(estimate.predicted_x_px), round(estimate.predicted_y_px)), (255, 140, 0), cv2.MARKER_CROSS, 18, 2)
        cv2.putText(color, f"{self.mode.upper()} frame {frame.frame_id}", (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        color_jpeg = cv2.imencode(".jpg", color, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
        depth_jpeg = cv2.imencode(".jpg", depth_preview(frame.depth_m, frame.depth_valid), [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
        if self.controller_state == "TRACK_ONLY" and result.target is not None:
            # Virtual image-space response only; no physical axis geometry is inferred.
            desired_yaw = (result.target.x_px / frame.color_bgr.shape[1] - 0.5) * 100
            desired_pitch = (0.5 - result.target.y_px / frame.color_bgr.shape[0]) * 50
            self.virtual_yaw_deg += max(-2.0, min(2.0, (desired_yaw - self.virtual_yaw_deg) * 0.25))
            self.virtual_pitch_deg += max(-1.0, min(1.0, (desired_pitch - self.virtual_pitch_deg) * 0.25))
        status = {
            "mode": self.mode, "running": True, "frame_id": frame.frame_id,
            "monotonic_ms": round((time.monotonic_ns() - self.start_ns) / 1e6),
            "target": target,
            "depth": {"valid": bool(np.any(frame.depth_valid)), "range_m": None},
            "controller": {"state": self.controller_state, "yaw_deg": round(self.virtual_yaw_deg, 2) if self.mode == "simulation" else None,
                           "pitch_deg": round(self.virtual_pitch_deg, 2) if self.mode == "simulation" else None,
                           "button_pressed": False, "feedback_available": False},
            "blockers": ["Physical motion and stock-toy outputs are disabled", "Metric registration is uncalibrated"],
            "rates": {"color_hz": 15.0, "depth_hz": 15.0, "processed_hz": 15.0},
        }
        with self.lock:
            self.frame_id = frame.frame_id
            self.status_data = status
            self.previews = {"color": color_jpeg, "depth": depth_jpeg}
        self.store.append(frame, receipt_ns, target)
        return status

    def status(self) -> dict:
        with self.lock:
            return self.status_data.copy()

    def preview(self, kind: str) -> bytes | None:
        with self.lock:
            return self.previews.get(kind)

    def update_config(self, config: DetectorConfig) -> DetectorConfig:
        with self.lock:
            self.config = config
            self.tracker.reset()
            self.controller_state = "DISARMED"
            self.status_data["controller"]["state"] = "DISARMED"
        return config

    def stop(self) -> dict:
        with self.lock:
            self.controller_state = "DISARMED"
            self.status_data["controller"]["state"] = "DISARMED"
        return self.status()
