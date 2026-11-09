from pathlib import Path
import time

from fastapi.testclient import TestClient
import cv2
import serial

from balloontrack.api import create_app
from balloontrack.recording import SessionStore
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene


def recorded_session(root: Path) -> str:
    store = SessionStore(root)
    session = store.start("simulation")
    scene = SimulatedScene()
    for index in range(3):
        store.append(scene.frame(index + 1, index * 0.1), time.monotonic_ns(), None)
    store.stop()
    return session["id"]


def test_replay_pause_seek_speed_and_mode_isolation(tmp_path: Path, monkeypatch) -> None:
    session_id = recorded_session(tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("replay opened a physical device")

    monkeypatch.setattr(cv2, "VideoCapture", forbidden)
    monkeypatch.setattr(serial, "Serial", forbidden)
    replay = Runtime(mode="replay", data_dir=tmp_path, replay_id=session_id)
    with TestClient(create_app(replay)) as client:
        initial = client.get("/api/replay/status").json()
        assert initial == {
            "frame_index": 0,
            "frame_count": 3,
            "paused": True,
            "speed": 1.0,
            "source_time_s": None,
        }
        assert (
            client.post("/api/replay/control", json={"action": "speed", "speed": 3}).status_code
            == 422
        )
        assert (
            client.post(
                "/api/replay/control", json={"action": "seek", "frame_index": 99}
            ).status_code
            == 409
        )
        seek = client.post("/api/replay/control", json={"action": "seek", "frame_index": 1}).json()
        assert seek["frame_index"] == 1 and seek["paused"]
        assert client.get("/api/status").json()["controller"]["state"] == "DISARMED"
        assert (
            client.post("/api/replay/control", json={"action": "speed", "speed": 0.5}).json()[
                "speed"
            ]
            == 0.5
        )
        assert not client.post("/api/replay/control", json={"action": "play"}).json()["paused"]
        assert client.post("/api/replay/control", json={"action": "pause"}).json()["paused"]
    simulation = Runtime(data_dir=tmp_path)
    with TestClient(create_app(simulation)) as client:
        assert client.get("/api/replay/status").status_code == 409
        assert (
            client.post(
                "/api/replay/control", json={"action": "seek", "frame_index": 0}
            ).status_code
            == 409
        )
