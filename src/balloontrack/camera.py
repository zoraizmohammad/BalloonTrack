from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time

import cv2
import numpy as np


@dataclass(frozen=True)
class CameraFrame:
    color_bgr: np.ndarray
    receipt_monotonic_ns: int
    clock_domain: str = "host_monotonic_receipt"


@dataclass(frozen=True)
class CameraSettings:
    width_px: int
    height_px: int
    reported_fps: float | None
    dropped_reads: int
    source: str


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
        device: int | str,
        width_px: int = 640,
        height_px: int = 480,
        requested_fps: float = 15,
    ) -> None:
        self.device = device
        self.width_px = width_px
        self.height_px = height_px
        self.requested_fps = requested_fps
        self.capture = None
        self.dropped_reads = 0

    def open(self) -> CameraSettings:
        self.capture = cv2.VideoCapture(self.device)
        if not self.capture.isOpened():
            raise RuntimeError("UVC camera could not be opened; hardware mode remains unavailable")
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width_px)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height_px)
        self.capture.set(cv2.CAP_PROP_FPS, self.requested_fps)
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
            str(self.device),
        )
