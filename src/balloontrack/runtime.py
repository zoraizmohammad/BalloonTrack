from __future__ import annotations

from pathlib import Path
import hashlib
import queue
import subprocess
import threading
import time

import cv2
import numpy as np

from balloontrack.config import DetectorConfig
from balloontrack.calibration_store import CalibrationStore
from balloontrack.config_store import ConfigStore
from balloontrack.controller_link import InMemoryControllerLink, SIMULATED_PROFILE_DIGEST
from balloontrack.perception import detect_dark_balloon
from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedFrame, SimulatedScene, depth_preview
from balloontrack.sim_authorization import SimulatedAuthorization
from balloontrack.tracking import ImageTracker


def code_commit() -> str | None:
    repository = Path(__file__).resolve().parents[2]
    try:
        result = subprocess.run(
            ["git", "-c", f"safe.directory={repository.as_posix()}", "rev-parse", "HEAD"],
            cwd=repository,
            capture_output=True,
            text=True,
            timeout=1,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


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
        if (
            mode == "replay"
            and replay_id is not None
            and self.store.session_mode(replay_id) == "camera"
        ):
            raise ValueError(
                "camera-only recordings are available for dataset review; model replay is not implemented"
            )
        self.calibrations = CalibrationStore(data_dir)
        self.config_store = ConfigStore(data_dir)
        if frame_rate_hz <= 0 or frame_rate_hz > 30:
            raise ValueError("frame rate must be within (0, 30] Hz")
        self.scene = SimulatedScene(seed, width_px, height_px) if mode == "simulation" else None
        self.frame_rate_hz = frame_rate_hz
        self.replay_session_id = replay_id if mode == "replay" else None
        self.replay_rows = self.store.replay_index(replay_id or "") if mode == "replay" else None
        self.replay = self.store.replay_frames(replay_id or "") if mode == "replay" else None
        self.config = self.config_store.current()
        self.tracker = ImageTracker()
        self.lock = threading.Lock()
        self.process_lock = threading.RLock()
        self.replay_wake = threading.Event()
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
        self.authorization = SimulatedAuthorization() if mode == "simulation" else None
        self.controller_state = "TRACK_ONLY" if mode == "simulation" else "DISARMED"
        self.replay_index = 0
        self.replay_paused = mode == "replay"
        self.replay_speed = 1.0
        self.replay_epoch = 0
        self.replay_source_time_s: float | None = None
        self.start_ns = time.monotonic_ns()
        self.last_processed_ns: int | None = None
        self.measured_rate_hz = 0.0
        self.link_clock_ms = 0
        self.controller_link = InMemoryControllerLink() if mode == "simulation" else None
        if self.controller_link is not None:
            self.controller_link.connect(0)
            if not (
                self.controller_link.heartbeat(0)
                and self.controller_link.configure(SIMULATED_PROFILE_DIGEST, 0)
                and self.controller_link.track_only(0)
            ):
                raise RuntimeError("simulated controller handshake failed")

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
                "simulated_action_count": 0,
            },
            "blockers": [
                "Physical motion and stock-toy outputs are disabled",
                "Metric registration is uncalibrated",
            ],
            "rates": {"color_hz": 0.0, "depth_hz": 0.0, "processed_hz": 0.0},
            "recording_dropped_frames": 0,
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
        self.replay_wake.set()
        if self.thread is not None:
            self.thread.join(timeout=3)
            self.thread = None
        self.record_queue.join()
        if self.record_writer is not None:
            self.record_writer.join(timeout=3)
            self.record_writer = None
        if self.store.active_id is not None:
            try:
                self.store.stop(dropped_frames=self.recording_dropped)
            except OSError:
                self.store.active_id = None

    def _write_recordings(self) -> None:
        while not self.shutdown.is_set() or not self.record_queue.empty():
            try:
                frame, receipt_ns, target = self.record_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                self.store.append(frame, receipt_ns, target)
            except Exception as error:
                if self.store.active_id is not None:
                    try:
                        self.store.stop(dropped_frames=self.recording_dropped)
                    except Exception:
                        self.store.active_id = None
                self.recording_error = str(error)
            finally:
                self.record_queue.task_done()

    def finish_recording(self) -> dict:
        self.record_queue.join()
        return self.store.stop(dropped_frames=self.recording_dropped)

    def start_recording(self) -> dict:
        self.recording_dropped = 0
        self.recording_error = None
        active_calibration = self.calibrations.active()
        config_hash = hashlib.sha256(self.config.model_dump_json().encode()).hexdigest()
        calibration_hash = (
            hashlib.sha256(active_calibration.model_dump_json().encode()).hexdigest()
            if active_calibration
            else None
        )
        return self.store.start(
            self.mode,
            config_hash,
            active_calibration.profile_id if active_calibration else None,
            calibration_hash,
            code_commit(),
        )

    def _run(self) -> None:
        next_tick = time.monotonic()
        previous_replay_time_s: float | None = None
        while not self.shutdown.is_set():
            if self.mode == "simulation":
                assert self.scene is not None
                frame = self.scene.frame(
                    self.frame_id + 1, (self.frame_id + 1) / self.frame_rate_hz
                )
                self.process(frame)
                next_tick += 1 / self.frame_rate_hz
                self.shutdown.wait(max(0, next_tick - time.monotonic()))
                continue

            assert self.replay_rows is not None and self.replay_session_id is not None
            with self.lock:
                paused, index, epoch, speed = (
                    self.replay_paused,
                    self.replay_index,
                    self.replay_epoch,
                    self.replay_speed,
                )
            if paused or index >= len(self.replay_rows):
                with self.lock:
                    self.status_data["running"] = False
                    if index >= len(self.replay_rows):
                        self.replay_paused = True
                self.replay_wake.wait(0.1)
                self.replay_wake.clear()
                previous_replay_time_s = None
                next_tick = time.monotonic()
                continue
            frame = self.store.load_replay_frame(self.replay_session_id, self.replay_rows[index])
            if previous_replay_time_s is not None:
                next_tick += max(0, frame.time_s - previous_replay_time_s) / speed
                if self.replay_wake.wait(max(0, next_tick - time.monotonic())):
                    self.replay_wake.clear()
                    previous_replay_time_s = None
                    next_tick = time.monotonic()
                    continue
            with self.process_lock:
                with self.lock:
                    if epoch != self.replay_epoch or self.replay_paused:
                        previous_replay_time_s = None
                        next_tick = time.monotonic()
                        continue
                    self.replay_index = index + 1
                    self.replay_source_time_s = frame.time_s
                self.process(frame)
            previous_replay_time_s = frame.time_s

    def process(self, frame: SimulatedFrame) -> dict:
        with self.process_lock:
            return self._process_frame(frame)

    def _process_frame(self, frame: SimulatedFrame) -> dict:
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
        if self.authorization is not None:
            self.authorization.update_readiness(
                result.target is not None and estimate is not None and estimate.state == "measured",
                bool(np.any(frame.depth_valid)),
            )
            self.controller_state = self.authorization.state
        # The simulated controller uses the scene's virtual monotonic clock.
        now_ms = max(self.link_clock_ms, round(frame.time_s * 1000))
        self.link_clock_ms = now_ms
        if self.controller_link is not None and not self.controller_link.heartbeat(now_ms):
            assert self.authorization is not None
            self.authorization.stop()
            self.controller_state = "DISARMED"
        if self.controller_state in ("TRACK_ONLY", "READY") and result.target is not None:
            # Virtual image-space response only; no physical axis geometry is inferred.
            desired_yaw = (result.target.x_px / frame.color_bgr.shape[1] - 0.5) * 100
            desired_pitch = (0.5 - result.target.y_px / frame.color_bgr.shape[0]) * 50
            next_yaw = self.virtual_yaw_deg + max(
                -2.0, min(2.0, (desired_yaw - self.virtual_yaw_deg) * 0.25)
            )
            next_pitch = self.virtual_pitch_deg + max(
                -1.0, min(1.0, (desired_pitch - self.virtual_pitch_deg) * 0.25)
            )
            source_age_ms = max(0, now_ms - round(frame.time_s * 1000))
            if (
                self.controller_link is not None
                and self.controller_link.lease(now_ms) is not None
                and source_age_ms <= 100
                and self.controller_link.motion(next_yaw, next_pitch, source_age_ms, now_ms)
            ):
                self.virtual_yaw_deg = next_yaw
                self.virtual_pitch_deg = next_pitch
        link_telemetry = self.controller_link.poll(now_ms) if self.controller_link else None
        if link_telemetry is not None and link_telemetry.state != "TRACK_ONLY":
            assert self.authorization is not None
            self.authorization.stop()
            self.controller_state = "DISARMED"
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
                "button_pressed": (
                    self.authorization.button_pressed if self.authorization else False
                ),
                "feedback_available": False,
                "simulated_action_count": (
                    self.authorization.simulated_actions if self.authorization else 0
                ),
                "protocol_session": link_telemetry.session if link_telemetry else None,
                "protocol_rejected_frames": (
                    link_telemetry.rejected_frames if link_telemetry else None
                ),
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
            "recording_dropped_frames": self.recording_dropped,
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
                with self.lock:
                    self.status_data["recording_dropped_frames"] = self.recording_dropped
        return status

    def status(self) -> dict:
        with self.lock:
            return self.status_data.copy()

    def preview(self, kind: str) -> bytes | None:
        with self.lock:
            return self.previews.get(kind)

    def update_config(self, config: DetectorConfig) -> DetectorConfig:
        with self.process_lock, self.lock:
            self.config_store.save(config)
            self.config = config
            self.tracker.reset()
            if self.authorization is not None:
                self.authorization.stop()
            if self.controller_link is not None:
                self.controller_link.stop(self._elapsed_ms())
            self.controller_state = "DISARMED"
            self.status_data["controller"]["state"] = "DISARMED"
        return config

    def rollback_config(self) -> DetectorConfig:
        with self.process_lock, self.lock:
            config = self.config_store.rollback()
            self.config = config
            self.tracker.reset()
            if self.authorization is not None:
                self.authorization.stop()
            if self.controller_link is not None:
                self.controller_link.stop(self._elapsed_ms())
            self.controller_state = "DISARMED"
            self.status_data["controller"]["state"] = "DISARMED"
        return config

    def stop(self) -> dict:
        with self.process_lock, self.lock:
            if self.authorization is not None:
                self.authorization.stop()
            if self.controller_link is not None:
                self.controller_link.stop(self._elapsed_ms())
            self.controller_state = "DISARMED"
            self.status_data["controller"]["state"] = "DISARMED"
        return self.status()

    def simulated_button(self, pressed: bool) -> dict:
        if self.authorization is None:
            raise ValueError("simulated button is unavailable outside simulation mode")
        with self.process_lock:
            accepted = self.authorization.set_button(pressed)
            self.controller_state = self.authorization.state
            result = {
                "accepted_simulated_action": accepted,
                "state": self.controller_state,
                "simulated_action_count": self.authorization.simulated_actions,
            }
            with self.lock:
                self.status_data["controller"].update(
                    {
                        "state": self.controller_state,
                        "button_pressed": pressed,
                        "simulated_action_count": self.authorization.simulated_actions,
                    }
                )
        return result

    def simulated_track(self) -> dict:
        if self.authorization is None:
            raise ValueError("simulated tracking is unavailable outside simulation mode")
        with self.process_lock:
            if self.controller_link is None:
                raise ValueError("simulated controller is unavailable")
            if self.authorization.state != "DISARMED" or self.authorization.button_pressed:
                raise ValueError("release the simulated button and disarm before rearming tracking")
            if not self.controller_link.track_only(self._elapsed_ms()):
                raise ValueError("simulated controller link is unavailable")
            if not self.authorization.rearm_tracking():
                raise ValueError("release the simulated button and disarm before rearming tracking")
            self.controller_state = self.authorization.state
            with self.lock:
                self.status_data["controller"]["state"] = self.controller_state
        return self.status()

    def _elapsed_ms(self) -> int:
        return (
            self.link_clock_ms
            if self.controller_link is not None
            else max(0, round((time.monotonic_ns() - self.start_ns) / 1e6))
        )

    def replay_status(self) -> dict:
        if self.mode != "replay" or self.replay_rows is None:
            raise ValueError("replay controls are available only in replay mode")
        with self.lock:
            return {
                "frame_index": (
                    max(0, self.replay_index - 1) if self.replay_source_time_s is not None else 0
                ),
                "frame_count": len(self.replay_rows),
                "paused": self.replay_paused,
                "speed": self.replay_speed,
                "source_time_s": self.replay_source_time_s,
            }

    def control_replay(
        self, action: str, frame_index: int | None = None, speed: float | None = None
    ) -> dict:
        if self.mode != "replay" or self.replay_rows is None or self.replay_session_id is None:
            raise ValueError("replay controls are available only in replay mode")
        if action == "seek":
            if frame_index is None or not 0 <= frame_index < len(self.replay_rows):
                raise ValueError("seek index is outside the recording")
            with self.process_lock:
                with self.lock:
                    self.replay_paused = True
                    self.replay_epoch += 1
                    self.replay_index = frame_index + 1
                    self.controller_state = "DISARMED"
                self.tracker.reset()
                frame = self.store.load_replay_frame(
                    self.replay_session_id, self.replay_rows[frame_index]
                )
                self.process(frame)
                with self.lock:
                    self.replay_source_time_s = frame.time_s
                    self.status_data["running"] = False
        elif action == "play":
            with self.lock:
                if self.replay_index >= len(self.replay_rows):
                    raise ValueError("seek before replaying past the last frame")
                self.replay_paused = False
                self.replay_epoch += 1
        elif action == "pause":
            with self.lock:
                self.replay_paused = True
                self.replay_epoch += 1
                self.status_data["running"] = False
        elif action == "speed":
            if speed is None or not 0.25 <= speed <= 2.0:
                raise ValueError("speed must be from 0.25 to 2")
            with self.lock:
                self.replay_speed = speed
                self.replay_epoch += 1
        else:
            raise ValueError("unknown replay action")
        self.replay_wake.set()
        return self.replay_status()
