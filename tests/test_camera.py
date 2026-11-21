from pathlib import Path

import cv2
import numpy as np
import pytest

from balloontrack.camera import UVCCameraSource, VideoSource


class FakeCapture:
    def __init__(self, source):
        self.source = source
        self.values = {
            cv2.CAP_PROP_FRAME_WIDTH: 320,
            cv2.CAP_PROP_FRAME_HEIGHT: 240,
            cv2.CAP_PROP_FPS: 12,
        }
        self.reads = 0
        self.closed = False

    def isOpened(self):
        return True

    def set(self, key, value):
        self.values[key] = value
        return True

    def get(self, key):
        return self.values[key]

    def read(self):
        self.reads += 1
        return (True, np.zeros((240, 320, 3), np.uint8)) if self.reads == 1 else (False, None)

    def release(self):
        self.closed = True


def test_uvc_reports_negotiated_settings_and_receipt_time(monkeypatch) -> None:
    captured = FakeCapture(2)
    monkeypatch.setattr(cv2, "VideoCapture", lambda source, backend: captured)
    source = UVCCameraSource(2)
    settings = source.open()
    assert settings.width_px == 640 and settings.height_px == 480
    assert source.read().receipt_monotonic_ns > 0
    assert source.read() is None
    assert source.settings().dropped_reads == 1
    source.close()
    assert captured.closed


def test_missing_video_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        VideoSource(tmp_path / "missing.mp4").open()
