from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from balloontrack.api import create_app
from balloontrack.recording import SessionStore
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene


def test_timeline_marks_dropped_frames_and_source_clock_errors(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    scene = SimulatedScene()
    session = store.start("simulation")
    for frame_id, time_s in ((1, 0.0), (2, 0.1), (5, 0.7), (6, 0.8), (7, 0.8)):
        store.append(scene.frame(frame_id, time_s), 0, None)
    store.stop(dropped_frames=2)
    timeline = store.timeline(session["id"])
    assert timeline["frame_count"] == 5
    assert timeline["dropped_recording_frames"] == 2
    assert timeline["nominal_source_interval_s"] == pytest.approx(0.1)
    assert timeline["gap_count"] == 2
    assert timeline["gaps"][0]["missing_frame_ids"] == 2
    assert timeline["gaps"][0]["reason"] == "missing_frames"
    assert timeline["gaps"][1]["reason"] == "nonmonotonic_source_time"


def test_timeline_api_rejects_unknown_session(tmp_path: Path) -> None:
    with TestClient(create_app(Runtime(data_dir=tmp_path))) as client:
        response = client.get("/api/sessions/" + "a" * 32 + "/timeline")
    assert response.status_code == 400
