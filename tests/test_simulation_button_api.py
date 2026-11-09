from pathlib import Path

from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene


def test_simulation_button_never_authorizes_replay_or_repeats_press(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    client = TestClient(create_app(runtime))
    try:
        scene = SimulatedScene()
        for frame_id in range(1, 4):
            runtime.process(scene.frame(frame_id, frame_id / 15))
        assert client.get("/api/status").json()["controller"]["state"] == "READY"
        accepted = client.post("/api/simulation/button", json={"pressed": True}).json()
        assert accepted["accepted_simulated_action"]
        assert not client.post("/api/simulation/button", json={"pressed": True}).json()[
            "accepted_simulated_action"
        ]
        runtime.process(scene.frame(4, 4 / 15))
        assert client.get("/api/status").json()["controller"]["state"] == "WAIT_RELEASE"
        client.post("/api/simulation/button", json={"pressed": False})
        assert client.get("/api/status").json()["controller"]["state"] == "DISARMED"
        assert client.post("/api/simulation/track").status_code == 200
        assert client.post("/api/control/stop").json()["controller"]["state"] == "DISARMED"
    finally:
        client.close()

    replay_store = runtime.store
    session = replay_store.start("simulation")
    replay_store.append(scene.frame(10, 1), 1, None)
    replay_store.stop()
    replay = Runtime(mode="replay", data_dir=tmp_path, replay_id=session["id"])
    client = TestClient(create_app(replay))
    try:
        assert client.post("/api/simulation/button", json={"pressed": True}).status_code == 409
        assert client.post("/api/simulation/track").status_code == 409
    finally:
        client.close()
