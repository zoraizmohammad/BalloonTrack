from __future__ import annotations

import hashlib
import queue
import threading
import time
from pathlib import Path

import cv2

from balloontrack.calibration_store import CalibrationStore
from balloontrack.camera import CameraFrame, CameraSettings, LatestCameraCapture, UVCCameraSource
from balloontrack.config import DetectorConfig, ObservationSettings
from balloontrack.config_store import ConfigStore
from balloontrack.perception import BalloonModel, Detection, RedContourDetector
from balloontrack.recording import RecordedColorFrame, SessionStore
from balloontrack.tracking import TrackEstimate, VisualSelection


class ObservationRuntime:
    """Camera-only observation; this module never opens actuator or depth interfaces."""

    mode = "camera"

    def __init__(
        self,
        settings: ObservationSettings,
        capture: LatestCameraCapture | None = None,
        model: BalloonModel | None = None,
    ) -> None:
        self.settings = settings
        self.store = SessionStore(settings.data_dir)
        self.calibrations = CalibrationStore(settings.data_dir)
        self.config_store = ConfigStore(settings.data_dir)
        self.config = self.config_store.current()
        self.capture = capture or LatestCameraCapture(
            UVCCameraSource(
                settings.camera_device,
                settings.width_px,
                settings.height_px,
                settings.frame_rate_hz,
                settings.camera_properties,
            ),
            settings.camera_reopen_s,
        )
        self.model_error: str | None = None
        self.model: BalloonModel | RedContourDetector | None = model
        if self.model is None and settings.red_contour_demo:
            self.model = RedContourDetector()
        if (
            self.model is None
            and settings.model_path is not None
            and settings.model_metadata_path is not None
        ):
            try:
                self.model = BalloonModel(settings.model_path, settings.model_metadata_path)
            except (OSError, ValueError, cv2.error) as error:
                self.model_error = str(error)
        self.selection = VisualSelection()
        self.lock = threading.Lock()
        self.process_lock = threading.RLock()
        self.shutdown = threading.Event()
        self.thread: threading.Thread | None = None
        self.record_writer: threading.Thread | None = None
        self.record_queue: queue.Queue[tuple[RecordedColorFrame, int, dict | None]] = queue.Queue(
            maxsize=8
        )
        self.recording_dropped = 0
        self.recording_error: str | None = None
        self.processing_error: str | None = None
        self.last_result_ns: int | None = None
        self.processed_rate_hz = 0.0
        self.preview_jpeg: bytes | None = None
        self.last_settings: CameraSettings | None = None
        self.status_data: dict = {
            "mode": self.mode,
            "running": False,
            "frame_id": 0,
            "monotonic_ms": 0,
            "target": None,
            "detections": [],
            "visual_state": "NO_CAMERA",
            "depth": {"valid": False, "range_m": None, "source": "unavailable"},
            "controller": {
                "state": "UNAVAILABLE",
                "yaw_deg": None,
                "pitch_deg": None,
                "button_pressed": False,
                "feedback_available": False,
            },
            "blockers": [],
            "rates": {"color_hz": 0.0, "depth_hz": 0.0, "processed_hz": 0.0},
            "recording_dropped_frames": 0,
            "receipt_to_preview_ms": None,
        }

    def start(self) -> None:
        if self.thread is not None:
            return
        self.shutdown.clear()
        self.capture.start()
        self.record_writer = threading.Thread(
            target=self._write_recordings, name="balloontrack-camera-recording", daemon=True
        )
        self.record_writer.start()
        self.thread = threading.Thread(
            target=self._run, name="balloontrack-observation", daemon=True
        )
        self.thread.start()

    def close(self) -> None:
        self.shutdown.set()
        self.capture.close()
        if self.thread is not None:
            self.thread.join(timeout=2)
            self.thread = None
        self.record_queue.join()
        if self.record_writer is not None:
            self.record_writer.join(timeout=2)
            self.record_writer = None
        if self.store.active_id is not None:
            self.store.stop(dropped_frames=self.recording_dropped)

    def _write_recordings(self) -> None:
        while not self.shutdown.is_set() or not self.record_queue.empty():
            try:
                frame, receipt_ns, target = self.record_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                self.store.append(frame, receipt_ns, target)
            except Exception as error:
                self.recording_error = str(error)
                if self.store.active_id is not None:
                    try:
                        self.store.stop(dropped_frames=self.recording_dropped)
                    except Exception:
                        self.store.active_id = None
            finally:
                self.record_queue.task_done()

    def _run(self) -> None:
        after_sequence = 0
        while not self.shutdown.is_set():
            frame = self.capture.take_latest(after_sequence)
            if frame is None:
                continue
            after_sequence = frame.sequence
            if (
                time.monotonic_ns() - frame.receipt_monotonic_ns
                > self.settings.freshness_ms * 1_000_000
            ):
                continue
            try:
                self.process(frame)
                self.processing_error = None
            except (RuntimeError, ValueError, cv2.error) as error:
                self.processing_error = str(error)

    def process(self, frame: CameraFrame) -> dict:
        with self.process_lock:
            return self._process_frame(frame)

    def _process_frame(self, frame: CameraFrame) -> dict:
        start_ns = time.monotonic_ns()
        with self.lock:
            config = self.config
        detections: list[Detection] = []
        if self.model is not None:
            try:
                detections = self.model.detect(frame.color_bgr, config)
            except (ValueError, cv2.error) as error:
                self.model_error = str(error)
                self.model = None
                self.selection.reset()
        chosen, estimate, state, tracks, selection_changed = self.selection.update(
            detections,
            frame.receipt_monotonic_ns / 1e9,
            config.track_expiry_ms,
            config.prediction_ms,
        )
        if self.model is None:
            state = "MODEL_ERROR" if self.model_error else "MODEL_MISSING"
        target = None
        if estimate is not None:
            target = {
                "detected": chosen is not None and state == "TRACKING",
                "x_px": chosen.x_px if chosen is not None else None,
                "y_px": chosen.y_px if chosen is not None else None,
                "predicted_x_px": estimate.predicted_x_px,
                "predicted_y_px": estimate.predicted_y_px,
                "uncertainty_px": estimate.uncertainty_px,
                "track_state": state,
                "track_id": self.selection.selected_id,
                "box_xywh": chosen.box_xywh if chosen is not None else None,
                "score": chosen.score if chosen is not None else None,
            }
        track_ids = {
            id(detection): track_id for track_id, detection, _ in tracks if detection is not None
        }
        preview_jpeg = self._render_preview(frame, detections, chosen, tracks, track_ids, state)
        finished_ns = time.monotonic_ns()
        if self.last_result_ns is not None and finished_ns > self.last_result_ns:
            instant = 1e9 / (finished_ns - self.last_result_ns)
            self.processed_rate_hz = (
                instant
                if not self.processed_rate_hz
                else 0.8 * self.processed_rate_hz + 0.2 * instant
            )
        with self.capture.lock:
            settings = self.capture.settings
            capture_rate = self.capture.capture_rate_hz
            overwritten = self.capture.overwritten_frames
            dropped_reads = self.capture.source.dropped_reads
        if settings is not None:
            self.last_settings = settings
        status = {
            **self.status_data,
            "running": True,
            "frame_id": frame.sequence,
            "target": target,
            "detections": [
                {
                    "box_xywh": item.box_xywh,
                    "score": item.score,
                    "track_id": track_ids.get(id(item)),
                    "selected": item is chosen,
                }
                for item in detections
            ],
            "tracks": [
                {
                    "track_id": track_id,
                    "state": "TRACKING" if detection is not None else "PREDICTED",
                    "x_px": track_estimate.x_px,
                    "y_px": track_estimate.y_px,
                }
                for track_id, detection, track_estimate in tracks
            ],
            "selection_changed": selection_changed,
            "visual_state": state,
            "rates": {
                "color_hz": round(capture_rate, 2),
                "depth_hz": 0.0,
                "processed_hz": round(self.processed_rate_hz, 2) if self.model is not None else 0.0,
            },
            "preview_processing_hz": round(self.processed_rate_hz, 2),
            "recording_dropped_frames": self.recording_dropped,
            "camera": self._camera_details(settings, dropped_reads, overwritten),
            "detector": self._detector_details(),
            "processing_latency_ms": round((finished_ns - start_ns) / 1e6, 2),
            "receipt_to_preview_ms": round((finished_ns - frame.receipt_monotonic_ns) / 1e6, 2),
            "receipt_timestamp_kind": frame.clock_domain,
        }
        with self.lock:
            self.status_data = status
            self.preview_jpeg = preview_jpeg
            self.last_result_ns = finished_ns
        self._record_frame(frame, target)
        return status

    def _render_preview(
        self,
        frame: CameraFrame,
        detections: list[Detection],
        chosen: Detection | None,
        tracks: list[tuple[int, Detection | None, TrackEstimate]],
        track_ids: dict[int, int],
        state: str,
    ) -> bytes:
        annotated = frame.color_bgr.copy()
        for detection in detections:
            if detection.box_xywh is None:
                continue
            x, y, width, height = map(round, detection.box_xywh)
            selected = detection is chosen
            color = (0, 220, 255) if selected else (180, 180, 180)
            cv2.rectangle(annotated, (x, y), (x + width, y + height), color, 2)
            label = f"#{track_ids.get(id(detection), '?')}" + (" LOCK" if selected else "")
            cv2.putText(
                annotated, label, (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
            )
        for track_id, tracked_detection, estimate in tracks:
            if (
                state == "TRACKING"
                and chosen is not None
                and tracked_detection is chosen
                and self.config.prediction_ms > 0
            ):
                height, width = annotated.shape[:2]
                future_x = round(estimate.predicted_x_px)
                future_y = round(estimate.predicted_y_px)
                if 0 <= future_x < width and 0 <= future_y < height:
                    current = (round(estimate.x_px), round(estimate.y_px))
                    future = (future_x, future_y)
                    forecast_color = (255, 110, 255)
                    cv2.line(annotated, current, future, forecast_color, 2, cv2.LINE_AA)
                    cv2.drawMarker(annotated, future, forecast_color, cv2.MARKER_DIAMOND, 16, 2)
            if tracked_detection is None:
                position = (round(estimate.x_px), round(estimate.y_px))
                cv2.drawMarker(annotated, position, (255, 140, 0), cv2.MARKER_CROSS, 18, 2)
                cv2.putText(
                    annotated,
                    f"#{track_id} PREDICTED",
                    (position[0], max(18, position[1] - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 140, 0),
                    2,
                )
        if state == "TRACKING" and self.config.prediction_ms > 0:
            cv2.putText(
                annotated,
                f"LOOK-AHEAD +{self.config.prediction_ms} ms",
                (15, 53),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 110, 255),
                2,
            )
        if isinstance(self.model, RedContourDetector):
            cv2.putText(
                annotated,
                "RED CONTOUR DEMO",
                (15, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 180, 255),
                2,
            )
        elif self.model is None:
            cv2.putText(annotated, state, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 180, 255), 2)
        cv2.putText(
            annotated,
            f"FRAME #{frame.sequence}",
            (15, annotated.shape[0] - 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
        )
        ok, encoded = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
        if not ok:
            raise RuntimeError("camera preview encoding failed")
        return encoded.tobytes()

    def _record_frame(self, frame: CameraFrame, target: dict | None) -> None:
        if self.store.active_id is None:
            return
        record = RecordedColorFrame(
            frame.color_bgr, frame.sequence, frame.receipt_monotonic_ns / 1e9
        )
        measured_target = target if target is not None and target["detected"] else None
        try:
            self.record_queue.put_nowait((record, frame.receipt_monotonic_ns, measured_target))
        except queue.Full:
            self.recording_dropped += 1

    def _camera_details(self, settings, dropped_reads: int, overwritten: int) -> dict:
        mode = settings or self.last_settings
        return {
            "health": "OK" if settings is not None else "NO_CAMERA",
            "source": mode.source if mode else None,
            "backend": mode.backend if mode else None,
            "width_px": mode.width_px if mode else None,
            "height_px": mode.height_px if mode else None,
            "frame_width_px": mode.frame_width_px if mode else None,
            "frame_height_px": mode.frame_height_px if mode else None,
            "reported_fps": mode.reported_fps if mode else None,
            "requested_fps": mode.requested_fps if mode else self.settings.frame_rate_hz,
            "requested_properties": self.settings.camera_properties,
            "reported_properties": mode.reported_properties if mode else None,
            "property_set_results": mode.property_set_results if mode else None,
            "dropped_reads": dropped_reads,
            "overwritten_frames": overwritten,
        }

    def _detector_details(self) -> dict:
        if isinstance(self.model, RedContourDetector):
            return {"health": "RED_CONTOUR_DEMO", "backend": "OpenCV HSV and contours"}
        if self.model is None:
            return {
                "health": "MODEL_ERROR" if self.model_error else "MODEL_MISSING",
                "error": self.model_error,
            }
        return {
            "health": "READY",
            "backend": "OpenCV DNN ONNX",
            "input_size_px": self.model.input_size_px,
            "class_names": self.model.class_names,
            "weights_sha256": self.model.weights_sha256,
            "license": self.model.license,
            "source": self.model.source,
        }

    def status(self) -> dict:
        with self.capture.lock:
            settings = self.capture.settings
            capture_rate = self.capture.capture_rate_hz
            dropped_reads = self.capture.source.dropped_reads
            overwritten = self.capture.overwritten_frames
            camera_error = self.capture.error
            latest = self.capture.latest
        with self.lock:
            status = self.status_data.copy()
            last_result_ns = self.last_result_ns
        now_ns = time.monotonic_ns()
        receipt_age = (now_ns - latest.receipt_monotonic_ns) / 1e6 if latest is not None else None
        result_age = (now_ns - last_result_ns) / 1e6 if last_result_ns is not None else None
        camera_health = (
            "NO_CAMERA"
            if settings is None
            else (
                "STALE" if receipt_age is None or receipt_age > self.settings.freshness_ms else "OK"
            )
        )
        status["camera"] = self._camera_details(settings, dropped_reads, overwritten)
        status["camera"]["health"] = camera_health
        status["camera"]["error"] = camera_error
        status["detector"] = self._detector_details()
        status["recording_id"] = self.store.active_id
        status["recording_error"] = self.recording_error
        status["rates"] = {**status["rates"], "color_hz": round(capture_rate, 2)}
        status["receipt_age_ms"] = round(receipt_age, 2) if receipt_age is not None else None
        status["result_age_ms"] = round(result_age, 2) if result_age is not None else None
        status["monotonic_ms"] = round(now_ns / 1e6)
        status["blockers"] = (
            ([camera_error] if camera_error else [])
            + ([self.model_error] if self.model_error else [])
            + ([self.recording_error] if self.recording_error else [])
            + ([self.processing_error] if self.processing_error else [])
        )
        if (
            camera_health != "OK"
            or self.processing_error
            or result_age is None
            or result_age > self.settings.freshness_ms
        ):
            status["visual_state"] = "NO_CAMERA" if camera_health == "NO_CAMERA" else "STALE"
            status["target"] = None
            status["detections"] = []
        elif self.model is None:
            status["visual_state"] = "MODEL_ERROR" if self.model_error else "MODEL_MISSING"
        return status

    def preview(self, kind: str) -> bytes | None:
        if kind != "color" or self.status()["visual_state"] in ("NO_CAMERA", "STALE"):
            return None
        with self.lock:
            return self.preview_jpeg

    def update_config(self, config: DetectorConfig) -> DetectorConfig:
        with self.process_lock, self.lock:
            self.config_store.save(config)
            self.config = config
            self.selection.reset()
        return config

    def rollback_config(self) -> DetectorConfig:
        with self.process_lock, self.lock:
            self.config = self.config_store.rollback()
            self.selection.reset()
            return self.config

    def stop(self) -> dict:
        with self.process_lock, self.lock:
            self.selection.reset()
            self.status_data["target"] = None
            self.status_data["visual_state"] = "SEARCHING"
        return self.status()

    def start_recording(self, *, clip_type: str | None = None) -> dict:
        with self.process_lock:
            self.record_queue.join()
            session = self.store.start(
                "camera",
                hashlib.sha256(self.config.model_dump_json().encode()).hexdigest(),
                clip_type=clip_type,
            )
            self.recording_dropped = 0
            self.recording_error = None
            return session

    def finish_recording(self) -> dict:
        with self.process_lock:
            self.record_queue.join()
            return self.store.stop(dropped_frames=self.recording_dropped)

    def replay_status(self) -> dict:
        raise ValueError("replay controls are unavailable in camera mode")

    def control_replay(
        self, action: str, frame_index: int | None = None, speed: float | None = None
    ) -> dict:
        raise ValueError("replay controls are unavailable in camera mode")

    def simulated_button(self, pressed: bool) -> dict:
        raise ValueError("simulation controls are unavailable in camera mode")

    def simulated_track(self) -> dict:
        raise ValueError("simulation controls are unavailable in camera mode")
