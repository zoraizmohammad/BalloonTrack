from pathlib import Path
import queue
import time

import numpy as np
import cv2
import serial
from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.config import DetectorConfig
from balloontrack.perception import detect_dark_balloon
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene
from balloontrack.tracking import ImageTracker


def test_seeded_scene_and_detection() -> None:
    scene = SimulatedScene(seed=11)
    frame = scene.frame(1, 0.1)
    assert np.array_equal(frame.color_bgr, scene.frame(1, 0.1).color_bgr)
    result = detect_dark_balloon(frame.color_bgr, DetectorConfig())
    assert result.target is not None
    assert abs(result.target.x_px - frame.true_center_px[0]) < 2
    assert abs(result.target.y_px - frame.true_center_px[1]) < 2


def test_prediction_is_nonmutating_and_duplicate_is_ignored() -> None:
    scene = SimulatedScene()
    tracker = ImageTracker()
    first = detect_dark_balloon(scene.frame(1, 0.0).color_bgr, DetectorConfig()).target
    second = detect_dark_balloon(scene.frame(2, 0.1).color_bgr, DetectorConfig()).target
    tracker.update(first, 0.0, 120)
    before = tracker.update(second, 0.1, 120)
    state = tracker.filter.statePost.copy()
    query = tracker.estimate(300, "measured")
    duplicate = tracker.update(second, 0.1, 120)
    assert query is not None and before is not None and duplicate is not None
    assert np.array_equal(state, tracker.filter.statePost)
    assert duplicate.state == "duplicate"


def test_tracker_reacquires_after_occlusion_without_runaway_prediction() -> None:
    scene = SimulatedScene()
    tracker = ImageTracker()
    states = []
    for frame_id in range(1, 50):
        frame = scene.frame(frame_id, frame_id / 15)
        observation = detect_dark_balloon(frame.color_bgr, DetectorConfig()).target
        estimate = tracker.update(observation, frame.time_s, 120)
        if estimate:
            states.append(estimate.state)
            if estimate.state in ("measured", "reacquiring"):
                assert -20 <= estimate.predicted_x_px <= 660
    assert "reacquiring" in states
    assert any(
        state == "reacquiring" and "measured" in states[index + 1 : index + 5]
        for index, state in enumerate(states)
    )


def test_merged_console_uses_simulation_host(tmp_path: Path) -> None:
    with TestClient(create_app(Runtime(data_dir=tmp_path))) as client:
        page = client.get("/console")
        assert page.status_code == 200
        assert "BalloonTrack Console" in page.text
        assert "Synthetic RGB preview" in page.text
        assert client.get("/api/state").status_code == 404


def test_api_config_stop_record_and_replay(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    with TestClient(create_app(runtime)) as client:
        status = client.get("/api/status").json()
        assert status["mode"] == "simulation"
        assert (
            client.put(
                "/api/config",
                json={
                    "threshold": 999,
                    "min_area_px": 10,
                    "max_area_px": 1000,
                    "prediction_ms": 100,
                },
            ).status_code
            == 422
        )
        assert (
            client.put(
                "/api/config",
                json={
                    "threshold": 70,
                    "min_area_px": 1000,
                    "max_area_px": 100,
                    "prediction_ms": 100,
                },
            ).status_code
            == 422
        )
        started = client.post("/api/sessions/start").json()
        assert len(started["config_hash"]) == 64
        assert started["calibration_profile_id"] is None
        frame = SimulatedScene().frame(10, 1.0)
        runtime.process(frame)
        stopped = client.post("/api/sessions/stop").json()
        assert started["id"] == stopped["id"]
        assert stopped["frame_count"] >= 1
        assert stopped["dropped_frames"] == 0
        assert client.post("/api/control/stop").json()["controller"]["state"] == "DISARMED"
        assert client.post("/api/control/stop").status_code == 200
    replay = Runtime(mode="replay", data_dir=tmp_path, replay_id=started["id"])
    replay_frame = next(replay.replay)
    assert replay_frame.depth_m.shape == (100, 100)
    assert replay.process(replay_frame)["mode"] == "replay"


def test_hardware_mode_blocked_and_simulation_cannot_open_devices(
    tmp_path: Path, monkeypatch
) -> None:
    def forbidden(*args, **kwargs):
        raise AssertionError("physical device was opened")

    monkeypatch.setattr(cv2, "VideoCapture", forbidden)
    monkeypatch.setattr(serial, "Serial", forbidden)
    runtime = Runtime(data_dir=tmp_path)
    assert runtime.mode == "simulation"
    assert runtime.scene is not None
    runtime.process(runtime.scene.frame(1, 0.1))
    try:
        Runtime(mode="hardware", data_dir=tmp_path)
    except RuntimeError as error:
        assert "blocked" in str(error)
    else:
        raise AssertionError("hardware mode unexpectedly started")


def test_recording_queue_reports_overload(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    runtime.store.start("simulation")
    runtime.record_queue = queue.Queue(maxsize=1)
    assert runtime.scene is not None
    frame = runtime.scene.frame(1, 0.1)
    runtime.record_queue.put((frame, 0, None))
    runtime.process(frame)
    assert runtime.status()["recording_dropped_frames"] == 1
    assert runtime.store.stop(dropped_frames=runtime.recording_dropped)["dropped_frames"] == 1


def test_recording_write_failure_does_not_stop_tracking(tmp_path: Path, monkeypatch) -> None:
    runtime = Runtime(data_dir=tmp_path)

    def failed_write(*args, **kwargs):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(runtime.store, "append", failed_write)
    with TestClient(create_app(runtime)) as client:
        client.post("/api/sessions/start")
        for _ in range(100):
            if runtime.recording_error:
                break
            time.sleep(0.01)
        assert runtime.recording_error == "simulated disk failure"
        assert runtime.store.active_id is None
        assert client.get("/api/status").json()["mode"] == "simulation"
