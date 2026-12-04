import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.camera import CameraFrame, CameraSettings, LatestCameraCapture
from balloontrack.config import DetectorConfig, ObservationSettings
from balloontrack.observation import ObservationRuntime
from balloontrack.perception import BalloonModel, Detection
from balloontrack.tracking import VisualSelection


def wait_until(predicate, timeout=2):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    pytest.fail("condition did not become true")


class ScriptedSource:
    def __init__(self):
        self.frames = []
        self.opens = 0
        self.dropped_reads = 0
        self.closed = False
        self.lock = threading.Lock()

    def open(self):
        self.opens += 1
        self.closed = False
        return CameraSettings(320, 240, 15, self.dropped_reads, "test-camera", "fake", 15)

    def read(self):
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            with self.lock:
                if self.frames:
                    return self.frames.pop(0)
            time.sleep(0.01)
        self.dropped_reads += 1
        return None

    def close(self):
        self.closed = True


class FakeModel:
    input_size_px = 640
    class_names = ["balloon"]
    weights_sha256 = "test-only"
    license = "test-only"
    source = "synthetic test"

    def __init__(self, detections=None):
        self.detections = detections or []

    def detect(self, image, config):
        return self.detections


def camera_runtime(tmp_path, model=None):
    source = ScriptedSource()
    capture = LatestCameraCapture(source, retry_s=0.01)
    settings = ObservationSettings(data_dir=tmp_path, freshness_ms=100)
    return ObservationRuntime(settings, capture=capture, model=model), source


def test_camera_only_import_does_not_load_controller_or_depth_drivers():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, balloontrack.cli, balloontrack.observation; assert 'balloontrack.controller_link' not in sys.modules; assert 'balloontrack.depth' not in sys.modules",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_latest_frame_handoff_overwrites_old_frames_and_reconnects():
    source = ScriptedSource()
    received = time.monotonic_ns()
    source.frames = [
        CameraFrame(np.zeros((240, 320, 3), np.uint8), received + index) for index in range(20)
    ]
    capture = LatestCameraCapture(source, retry_s=0.01)
    capture.start()
    try:
        wait_until(lambda: capture.sequence >= 20)
        latest = capture.take_latest(0)
        assert latest is not None and latest.sequence == 20
        assert capture.overwritten_frames >= 19
        wait_until(lambda: source.opens >= 2)
        assert source.dropped_reads >= 1
    finally:
        capture.close()
    assert source.closed


def test_no_camera_model_missing_stale_and_recovery(tmp_path):
    runtime, source = camera_runtime(tmp_path)
    with TestClient(create_app(runtime)) as client:
        wait_until(lambda: source.opens >= 1)
        assert client.get("/api/status").json()["visual_state"] == "STALE"
        frame = CameraFrame(np.zeros((240, 320, 3), np.uint8), time.monotonic_ns())
        source.frames.append(frame)
        wait_until(lambda: runtime.status()["frame_id"] >= 1)
        status = client.get("/api/status").json()
        assert status["visual_state"] == "MODEL_MISSING"
        assert status["depth"] == {"valid": False, "range_m": None, "source": "unavailable"}
        assert status["camera"]["backend"] == "fake"
        assert status["camera"]["frame_width_px"] == 320
        assert status["rates"]["processed_hz"] == 0
        assert status["receipt_to_preview_ms"] >= status["processing_latency_ms"] >= 0
        assert status["result_age_ms"] >= 0
        assert runtime.preview("color") is not None
        assert client.get("/api/preview/depth").status_code == 404
        wait_until(lambda: runtime.status()["visual_state"] in ("STALE", "NO_CAMERA"))
        assert runtime.preview("color") is None
        wait_until(lambda: runtime.status()["visual_state"] == "NO_CAMERA")
        assert client.post("/api/simulation/button", json={"pressed": True}).status_code == 409
        source.frames.append(CameraFrame(np.zeros((240, 320, 3), np.uint8), time.monotonic_ns()))
        wait_until(lambda: runtime.status()["frame_id"] >= 2)


def test_missing_camera_does_not_prevent_api_startup(tmp_path):
    class MissingSource(ScriptedSource):
        def open(self):
            self.opens += 1
            raise RuntimeError("camera not attached")

    source = MissingSource()
    runtime = ObservationRuntime(
        ObservationSettings(data_dir=tmp_path),
        capture=LatestCameraCapture(source, retry_s=0.01),
    )
    with TestClient(create_app(runtime)) as client:
        wait_until(lambda: source.opens >= 2)
        status = client.get("/api/status").json()
        assert status["visual_state"] == "NO_CAMERA"
        assert status["camera"]["error"] == "camera not attached"
        assert status["detector"]["health"] == "MODEL_MISSING"
        assert status["receipt_to_preview_ms"] is None


def test_camera_config_rejects_unknown_properties_and_invalid_roi():
    with pytest.raises(ValueError, match="camera_properties"):
        ObservationSettings(camera_properties={"servo_speed": 100})
    with pytest.raises(ValueError, match="roi"):
        DetectorConfig(roi=(0.8, 0, 0.3, 1))
    with pytest.raises(ValueError, match="red_contour_demo"):
        ObservationSettings(
            red_contour_demo=True,
            model_path=Path("model.onnx"),
            model_metadata_path=Path("metadata.json"),
        )


def test_opt_in_red_demo_tracks_only_round_red_candidate_in_roi(tmp_path):
    runtime = ObservationRuntime(
        ObservationSettings(data_dir=tmp_path, red_contour_demo=True),
        capture=LatestCameraCapture(ScriptedSource(), retry_s=0.01),
    )
    runtime.update_config(DetectorConfig(roi=(0, 0, 0.5, 1)))
    image = np.zeros((240, 320, 3), np.uint8)
    cv2.circle(image, (80, 100), 22, (0, 0, 255), -1)
    cv2.rectangle(image, (10, 10), (45, 45), (0, 0, 255), -1)
    cv2.circle(image, (240, 100), 22, (0, 0, 255), -1)
    status = runtime.process(CameraFrame(image, time.monotonic_ns(), sequence=1))
    assert status["detector"]["health"] == "RED_CONTOUR_DEMO"
    assert status["visual_state"] == "TRACKING"
    assert len(status["detections"]) == 1
    assert status["target"]["x_px"] == pytest.approx(80, abs=1)
    assert status["target"]["y_px"] == pytest.approx(100, abs=1)
    assert status["depth"]["range_m"] is None


def test_typed_camera_clip_records_without_a_model(tmp_path):
    source = ScriptedSource()
    runtime = ObservationRuntime(
        ObservationSettings(data_dir=tmp_path, freshness_ms=1000),
        capture=LatestCameraCapture(source, retry_s=0.01),
    )
    with TestClient(create_app(runtime)) as client:
        source.frames.append(CameraFrame(np.zeros((240, 320, 3), np.uint8), time.monotonic_ns()))
        wait_until(lambda: runtime.status()["frame_id"] >= 1)
        assert client.get("/recordings").status_code == 200
        assert client.get("/console").status_code == 404
        assert client.post("/api/sessions/start?clip_type=other").status_code == 422
        started = client.post("/api/sessions/start?clip_type=balloon_motion")
        assert started.status_code == 200
        assert started.json()["clip_type"] == "balloon_motion"
        runtime.process(
            CameraFrame(np.zeros((240, 320, 3), np.uint8), time.monotonic_ns(), sequence=2)
        )
        stopped = client.post("/api/sessions/stop")
        assert stopped.status_code == 200
        assert stopped.json()["frame_count"] >= 1
        assert stopped.json()["clip_type"] == "balloon_motion"
        assert client.get("/api/sessions").json()[0]["clip_type"] == "balloon_motion"


def test_tuning_waits_for_inflight_observation_before_reset(tmp_path):
    entered = threading.Event()
    release = threading.Event()
    applied = threading.Event()

    class SlowModel(FakeModel):
        def detect(self, image, config):
            entered.set()
            assert release.wait(2)
            return [Detection(100, 100, 400, (90, 90, 20, 20), 0.9)]

    runtime, _ = camera_runtime(tmp_path, SlowModel())
    frame = CameraFrame(np.zeros((240, 320, 3), np.uint8), time.monotonic_ns(), sequence=1)
    worker = threading.Thread(target=runtime.process, args=(frame,))
    worker.start()
    assert entered.wait(2)

    def apply():
        runtime.update_config(DetectorConfig(score_threshold=0.7))
        applied.set()

    updater = threading.Thread(target=apply)
    updater.start()
    assert not applied.wait(0.05)
    release.set()
    worker.join(2)
    updater.join(2)
    assert applied.is_set()
    assert runtime.selection.selected_id is None


def test_tracking_association_dropout_expiry_and_new_selection():
    selection = VisualSelection()
    first = Detection(100, 100, 400, (90, 90, 20, 20), 0.9)
    second = Detection(300, 100, 400, (290, 90, 20, 20), 0.8)
    _, _, state, tracks, changed = selection.update([first, second], 1.0, 300, 0)
    assert state == "TRACKING" and changed and len(tracks) == 2
    selected_id = selection.selected_id
    _, _, state, _, changed = selection.update([second, first], 1.05, 300, 0)
    assert state == "TRACKING" and selection.selected_id == selected_id and not changed
    _, _, state, _, _ = selection.update([], 1.15, 300, 0)
    assert state == "PREDICTED"
    _, _, state, _, _ = selection.update([], 1.4, 300, 0)
    assert state == "LOST" and selection.selected_id is None
    _, _, state, _, changed = selection.update([second], 1.45, 300, 0)
    assert state == "TRACKING" and changed and selection.selected_id != selected_id


def test_model_metadata_rejects_generic_classes_and_maps_letterbox_roi(tmp_path, monkeypatch):
    weights = tmp_path / "balloon.onnx"
    weights.write_bytes(b"fake test weights")
    metadata = tmp_path / "metadata.json"
    details = {
        "format": "yolov8_onnx_xywh",
        "input_size_px": 640,
        "license": "test",
        "source": "synthetic test",
        "class_names": ["sports ball", "kite"],
    }
    metadata.write_text(json.dumps(details))
    with pytest.raises(ValueError, match="balloon class"):
        BalloonModel(weights, metadata)

    class FakeNet:
        def setInput(self, blob):
            assert blob.shape == (1, 3, 640, 640)

        def forward(self):
            return np.array([[[320], [320], [80], [80], [0.9]]], np.float32)

    details["class_names"] = ["balloon"]
    metadata.write_text(json.dumps(details))
    monkeypatch.setattr(cv2.dnn, "readNetFromONNX", lambda path: FakeNet())
    model = BalloonModel(weights, metadata)
    config = DetectorConfig(roi=(0.25, 0.25, 0.5, 0.5))
    detections = model.detect(np.zeros((480, 640, 3), np.uint8), config)
    assert len(detections) == 1
    assert detections[0].box_xywh == pytest.approx((300, 220, 40, 40))
    assert model.weights_sha256 != ""


def test_observation_recording_has_no_depth_artifact(tmp_path):
    runtime, _ = camera_runtime(tmp_path, FakeModel())
    runtime.start()
    try:
        session = runtime.start_recording()
        assert session["schema_version"] == 3
        image = np.zeros((240, 320, 3), np.uint8)
        frame = CameraFrame(image, time.monotonic_ns(), sequence=1)
        runtime.process(frame)
        stopped = runtime.finish_recording()
        assert stopped["frame_count"] == 1
        assert runtime.store.replay_index(session["id"])[0][3] == ""
        assert list((tmp_path / session["id"]).glob("*.npz")) == []
        assert runtime.status()["depth"]["range_m"] is None
    finally:
        runtime.close()
