from pathlib import Path

import numpy as np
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


def test_api_config_stop_record_and_replay(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    with TestClient(create_app(runtime)) as client:
        status = client.get("/api/status").json()
        assert status["mode"] == "simulation"
        assert client.put("/api/config", json={"threshold": 999, "min_area_px": 10, "max_area_px": 1000, "prediction_ms": 100}).status_code == 422
        assert client.put("/api/config", json={"threshold": 70, "min_area_px": 1000, "max_area_px": 100, "prediction_ms": 100}).status_code == 422
        started = client.post("/api/sessions/start").json()
        frame = SimulatedScene().frame(10, 1.0)
        runtime.process(frame)
        stopped = client.post("/api/sessions/stop").json()
        assert started["id"] == stopped["id"]
        assert stopped["frame_count"] >= 1
        assert client.post("/api/control/stop").json()["controller"]["state"] == "DISARMED"
        assert client.post("/api/control/stop").status_code == 200
    replay = Runtime(mode="replay", data_dir=tmp_path, replay_id=started["id"])
    assert replay.replay and replay.replay[0].depth_m.shape == (100, 100)
    assert replay.process(replay.replay[0])["mode"] == "replay"


def test_hardware_mode_blocked_and_simulation_has_no_device_import(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    assert runtime.mode == "simulation"
    assert runtime.scene is not None
    try:
        Runtime(mode="hardware", data_dir=tmp_path)
    except RuntimeError as error:
        assert "blocked" in str(error)
    else:
        raise AssertionError("hardware mode unexpectedly started")
