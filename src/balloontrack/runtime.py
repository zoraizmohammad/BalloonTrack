from __future__ import annotations

from pathlib import Path
import queue
import sqlite3
import threading
import time

import cv2
import numpy as np

from balloontrack.config import DetectorConfig
from balloontrack.calibration_store import CalibrationStore
from balloontrack.perception import detect_dark_balloon
from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedFrame, SimulatedScene, depth_preview
from balloontrack.tracking import ImageTracker


class Runtime:
    def __init__(
        self,
        mode: str = "simulation",
        data_dir: Path = Path("data"),
        replay_id: str | None = None,
        seed: int = 7,
        width_px: int = 640,
        height_px: int = 480,
        frame_rate_hz: float = 15,
    ) -> None:
        if mode not in ("simulation", "replay", "hardware"):
            raise ValueError("unknown mode")
        if mode == "hardware":
            raise RuntimeError(
                "hardware mode is blocked until a reviewed profile, calibrated geometry, controller transport and physical checks exist"
            )
        self.mode = mode
        self.store = SessionStore(data_dir)
        self.calibrations = CalibrationStore(data_dir)
        if frame_rate_hz <= 0 or frame_rate_hz > 30:
            raise ValueError("frame rate must be within (0, 30] Hz")
        self.scene = SimulatedScene(seed, width_px, height_px) if mode == "simulation" else None
        self.frame_rate_hz = frame_rate_hz
        self.replay = self.store.replay_frames(replay_id or "") if mode == "replay" else None
        self.config = DetectorConfig()
        self.tracker = ImageTracker()
        self.lock = threading.Lock()
        self.shutdown = threading.Event()
        self.thread: threading.Thread | None = None
        self.record_writer: threading.Thread | None = None
        self.record_queue: queue.Queue[tuple[SimulatedFrame, int, dict | None]] = queue.Queue(
            maxsize=8
        )
        self.recording_dropped = 0
        self.recording_error: str | None = None
        self.frame_id = 0
        self.status_data: dict = self._initial_status()
        self.previews: dict[str, bytes] = {}
        self.virtual_yaw_deg = 0.0
        self.virtual_pitch_deg = 0.0
        self.controller_state = "TRACK_ONLY" if mode == "simulation" else "DISARMED"
        self.replay_index = 0
        self.start_ns = time.monotonic_ns()
        self.last_processed_ns: int | None = None
        self.measured_rate_hz = 0.0

    def _initial_status(self) -> dict:
        return {
            "mode": self.mode,
            "running": False,
            "frame_id": 0,
            "monotonic_ms": 0,
            "target": None,
            "depth": {"valid": False, "range_m": None},
            "controller": {
                "state": "DISARMED",
                "yaw_deg": None,
                "pitch_deg": None,
                "button_pressed": False,
                "feedback_available": False,
            },
            "blockers": [
                "Physical motion and stock-toy outputs are disabled",
                "Metric registration is uncalibrated",
            ],
            "rates": {"color_hz": 0.0, "depth_hz": 0.0, "processed_hz": 0.0},
        }

    def start(self) -> None:
        if self.thread is not None:
            return
        self.shutdown.clear()
        self.record_writer = threading.Thread(
            target=self._write_recordings, name="balloontrack-recording", daemon=True
        )
        self.record_writer.start()
        self.thread = threading.Thread(target=self._run, name="balloontrack-runtime", daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.shutdown.set()
        if self.thread is not None:
            self.thread.join(timeout=3)
            self.thread = None
        self.record_queue.join()
        if self.record_writer is not None:
            self.record_writer.join(timeout=3)
            self.record_writer = None
        if self.store.active_id is not None:
            self.store.stop()

    def _write_recordings(self) -> None:
        while not self.shutdown.is_set() or not self.record_queue.empty():
            try:
                frame, receipt_ns, target = self.record_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                self.store.append(frame, receipt_ns, target)
            except (OSError, sqlite3.Error, ValueError) as error:
                self.recording_error = str(error)
                if self.store.active_id is not None:
                    self.store.stop()
            finally:
                self.record_queue.task_done()

    def finish_recording(self) -> dict:
        self.record_queue.join()
        return self.store.stop()

    def _run(self) -> None:
        next_tick = time.monotonic()
        previous_replay_time_s: float | None = None
        while not self.shutdown.is_set():
            if self.mode == "simulation":
                assert self.scene is not None
                frame = self.scene.frame(
                    self.frame_id + 1, (time.monotonic_ns() - self.start_ns) / 1e9
                )
            else:
                assert self.replay is not None
                try:
                    frame = next(self.replay)
                except StopIteration:
                    with self.lock:
                        self.status_data["running"] = False
                    self.shutdown.set()
                    break
                self.replay_index += 1
                if previous_replay_time_s is not None:
                    next_tick += max(0, frame.time_s - previous_replay_time_s)
                    self.shutdown.wait(max(0, next_tick - time.monotonic()))
                previous_replay_time_s = frame.time_s
            self.process(frame)
            if self.mode == "simulation":
                next_tick += 1 / self.frame_rate_hz
                self.shutdown.wait(max(0, next_tick - time.monotonic()))

    def process(self, frame: SimulatedFrame) -> dict:
        receipt_ns = time.monotonic_ns()
        if self.last_processed_ns is not None:
            interval = max(1, receipt_ns - self.last_processed_ns)
            instantaneous_rate = 1e9 / interval
            self.measured_rate_hz = (
                instantaneous_rate
                if self.measured_rate_hz == 0
                else 0.8 * self.measured_rate_hz + 0.2 * instantaneous_rate
            )
        self.last_processed_ns = receipt_ns
        with self.lock:
            config = self.config
        result = detect_dark_balloon(frame.color_bgr, config)
        estimate = self.tracker.update(result.target, frame.time_s, config.prediction_ms)
        target = None
        if result.target is not None:
            prediction = (
                estimate
                if estimate is not None and estimate.state not in ("outlier", "duplicate")
                else None
            )
            target = {
                "detected": True,
                "x_px": result.target.x_px,
                "y_px": result.target.y_px,
                "predicted_x_px": prediction.predicted_x_px if prediction else None,
                "predicted_y_px": prediction.predicted_y_px if prediction else None,
                "uncertainty_px": estimate.uncertainty_px if estimate else None,
                "track_state": estimate.state if estimate else "lost",
            }
        color = frame.color_bgr.copy()
        if result.target is not None:
            cv2.circle(
                color, (round(result.target.x_px), round(result.target.y_px)), 5, (0, 208, 255), 2
            )
        if estimate is not None and estimate.state not in ("outlier", "duplicate"):
            cv2.drawMarker(
                color,
                (round(estimate.predicted_x_px), round(estimate.predicted_y_px)),
                (255, 140, 0),
                cv2.MARKER_CROSS,
                18,
                2,
            )
        cv2.putText(
            color,
            f"{self.mode.upper()} frame {frame.frame_id}",
            (15, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2,
        )
        color_jpeg = cv2.imencode(".jpg", color, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
        depth_jpeg = cv2.imencode(
            ".jpg", depth_preview(frame.depth_m, frame.depth_valid), [cv2.IMWRITE_JPEG_QUALITY, 75]
        )[1].tobytes()
        if self.controller_state == "TRACK_ONLY" and result.target is not None:
            # Virtual image-space response only; no physical axis geometry is inferred.
            desired_yaw = (result.target.x_px / frame.color_bgr.shape[1] - 0.5) * 100
            desired_pitch = (0.5 - result.target.y_px / frame.color_bgr.shape[0]) * 50
            self.virtual_yaw_deg += max(-2.0, min(2.0, (desired_yaw - self.virtual_yaw_deg) * 0.25))
            self.virtual_pitch_deg += max(
                -1.0, min(1.0, (desired_pitch - self.virtual_pitch_deg) * 0.25)
            )
        status = {
            "mode": self.mode,
            "running": True,
            "frame_id": frame.frame_id,
            "monotonic_ms": round((time.monotonic_ns() - self.start_ns) / 1e6),
            "target": target,
            "depth": {"valid": bool(np.any(frame.depth_valid)), "range_m": None},
            "controller": {
                "state": self.controller_state,
                "yaw_deg": round(self.virtual_yaw_deg, 2) if self.mode == "simulation" else None,
                "pitch_deg": (
                    round(self.virtual_pitch_deg, 2) if self.mode == "simulation" else None
                ),
                "button_pressed": False,
                "feedback_available": False,
            },
            "blockers": [
                "Physical motion and stock-toy outputs are disabled",
                "Metric registration is uncalibrated",
            ]
            + (
                [f"Recording stopped after storage error: {self.recording_error}"]
                if self.recording_error
                else []
            ),
            "rates": {
                "color_hz": round(self.measured_rate_hz, 2),
                "depth_hz": round(self.measured_rate_hz, 2),
                "processed_hz": round(self.measured_rate_hz, 2),
            },
        }
        with self.lock:
            self.frame_id = frame.frame_id
            self.status_data = status
            self.previews = {"color": color_jpeg, "depth": depth_jpeg}
        if self.store.active_id is not None:
            try:
                self.record_queue.put_nowait((frame, receipt_ns, target))
            except queue.Full:
                self.recording_dropped += 1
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
