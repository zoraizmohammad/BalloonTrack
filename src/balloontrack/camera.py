from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import glob
import sys
import threading
import time

import cv2
import numpy as np


@dataclass(frozen=True)
class CameraFrame:
    color_bgr: np.ndarray
    receipt_monotonic_ns: int
    clock_domain: str = "host_monotonic_receipt"
    sequence: int = 0


@dataclass(frozen=True)
class CameraSettings:
    width_px: int
    height_px: int
    reported_fps: float | None
    dropped_reads: int
    source: str
    backend: str = "unknown"
    requested_fps: float | None = None
    reported_properties: dict[str, float] | None = None
    property_set_results: dict[str, bool] | None = None
    frame_width_px: int | None = None
    frame_height_px: int | None = None


CAMERA_PROPERTIES = {
    "exposure": cv2.CAP_PROP_EXPOSURE,
    "auto_exposure": cv2.CAP_PROP_AUTO_EXPOSURE,
    "brightness": cv2.CAP_PROP_BRIGHTNESS,
    "contrast": cv2.CAP_PROP_CONTRAST,
    "saturation": cv2.CAP_PROP_SATURATION,
    "gain": cv2.CAP_PROP_GAIN,
    "focus": cv2.CAP_PROP_FOCUS,
    "autofocus": cv2.CAP_PROP_AUTOFOCUS,
}


class VideoSource:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.capture: cv2.VideoCapture | None = None
        self.dropped_reads = 0

    def open(self) -> CameraSettings:
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self.capture = cv2.VideoCapture(str(self.path))
        if not self.capture.isOpened():
            raise RuntimeError("video file could not be decoded")
        return self.settings()

    def settings(self) -> CameraSettings:
        if self.capture is None:
            raise RuntimeError("source is not open")
        reported = self.capture.get(cv2.CAP_PROP_FPS)
        return CameraSettings(
            int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            reported if reported > 0 else None,
            self.dropped_reads,
            str(self.path),
        )

    def read(self) -> CameraFrame | None:
        if self.capture is None:
            raise RuntimeError("source is not open")
        ok, image = self.capture.read()
        received = time.monotonic_ns()
        if not ok:
            self.dropped_reads += 1
            return None
        return CameraFrame(image, received)

    def close(self) -> None:
        if self.capture is not None:
            self.capture.release()
            self.capture = None


class UVCCameraSource(VideoSource):
    def __init__(
        self,
        device: int | str = "auto",
        width_px: int = 640,
        height_px: int = 480,
        requested_fps: float = 15,
        properties: dict[str, float] | None = None,
    ) -> None:
        self.device = device
        self.width_px = width_px
        self.height_px = height_px
        self.requested_fps = requested_fps
        self.properties = properties or {}
        self.property_set_results: dict[str, bool] = {}
        self.capture = None
        self.dropped_reads = 0
        self.resolved_device: int | str = device

    @staticmethod
    def available_devices() -> list[str]:
        return sorted(glob.glob("/dev/v4l/by-id/*-video-index0")) or sorted(
            glob.glob("/dev/video[0-9]*")
        )

    def _resolve_device(self) -> int | str:
        if self.device != "auto":
            return self.device
        devices = self.available_devices()
        if len(devices) != 1:
            raise RuntimeError(
                f"select a camera device explicitly; found {len(devices)} candidates: {devices}"
            )
        return devices[0]

    def open(self) -> CameraSettings:
        self.resolved_device = self._resolve_device()
        backend = cv2.CAP_V4L2 if sys.platform.startswith("linux") else cv2.CAP_ANY
        self.capture = cv2.VideoCapture(self.resolved_device, backend)
        if not self.capture.isOpened():
            self.close()
            raise RuntimeError(f"UVC camera could not be opened: {self.resolved_device}")
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width_px)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height_px)
        self.capture.set(cv2.CAP_PROP_FPS, self.requested_fps)
        self.property_set_results = {
            name: bool(self.capture.set(CAMERA_PROPERTIES[name], value))
            for name, value in self.properties.items()
        }
        return self.settings()

    def settings(self) -> CameraSettings:
        if self.capture is None:
            raise RuntimeError("source is not open")
        reported = self.capture.get(cv2.CAP_PROP_FPS)
        return CameraSettings(
            int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            reported if reported > 0 else None,
            self.dropped_reads,
            str(self.resolved_device),
            self.capture.getBackendName() if hasattr(self.capture, "getBackendName") else "unknown",
            self.requested_fps,
            {name: float(self.capture.get(CAMERA_PROPERTIES[name])) for name in self.properties},
            self.property_set_results.copy(),
        )

    def read(self) -> CameraFrame | None:
        frame = super().read()
        if frame is not None and (
            frame.color_bgr is None
            or frame.color_bgr.ndim != 3
            or frame.color_bgr.shape[2] != 3
            or min(frame.color_bgr.shape[:2]) <= 0
        ):
            self.dropped_reads += 1
            return None
        return frame


class LatestCameraCapture:
    """One-frame handoff; acquisition never queues old images behind inference."""

    def __init__(self, source: UVCCameraSource, retry_s: float = 1.0) -> None:
        self.source = source
        self.retry_s = retry_s
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.shutdown = threading.Event()
        self.thread: threading.Thread | None = None
        self.latest: CameraFrame | None = None
        self.sequence = 0
        self.overwritten_frames = 0
        self.consumed_sequence = 0
        self.capture_rate_hz = 0.0
        self.previous_receipt_ns: int | None = None
        self.settings: CameraSettings | None = None
        self.error: str | None = None

    def start(self) -> None:
        if self.thread is not None:
            return
        self.shutdown.clear()
        self.thread = threading.Thread(target=self._run, name="balloontrack-camera", daemon=True)
        self.thread.start()

    def _run(self) -> None:
        while not self.shutdown.is_set():
            try:
                settings = self.source.open()
                with self.lock:
                    self.settings, self.error = settings, None
                while not self.shutdown.is_set():
                    frame = self.source.read()
                    if frame is None:
                        raise RuntimeError("camera read failed or camera disconnected")
                    with self.lock:
                        self.sequence += 1
                        if self.settings is not None:
                            self.settings = replace(
                                self.settings,
                                frame_width_px=frame.color_bgr.shape[1],
                                frame_height_px=frame.color_bgr.shape[0],
                            )
                        if (
                            self.previous_receipt_ns is not None
                            and frame.receipt_monotonic_ns > self.previous_receipt_ns
                        ):
                            instant = 1e9 / (frame.receipt_monotonic_ns - self.previous_receipt_ns)
                            self.capture_rate_hz = (
                                instant
                                if not self.capture_rate_hz
                                else 0.8 * self.capture_rate_hz + 0.2 * instant
                            )
                        self.previous_receipt_ns = frame.receipt_monotonic_ns
                        if (
                            self.latest is not None
                            and self.latest.sequence > self.consumed_sequence
                        ):
                            self.overwritten_frames += 1
                        self.latest = CameraFrame(
                            frame.color_bgr,
                            frame.receipt_monotonic_ns,
                            frame.clock_domain,
                            self.sequence,
                        )
                    self.wake.set()
            except (RuntimeError, OSError, ValueError, cv2.error) as error:
                with self.lock:
                    self.error, self.settings = str(error), None
                self.wake.set()
            finally:
                self.source.close()
            self.shutdown.wait(self.retry_s)

    def take_latest(self, after_sequence: int, timeout_s: float = 0.1) -> CameraFrame | None:
        self.wake.wait(timeout_s)
        self.wake.clear()
        with self.lock:
            if self.latest is None or self.latest.sequence <= after_sequence:
                return None
            self.consumed_sequence = self.latest.sequence
            return self.latest

    def close(self) -> None:
        self.shutdown.set()
        self.wake.set()
        self.source.close()
        if self.thread is not None:
            self.thread.join(timeout=2)
            self.thread = None
