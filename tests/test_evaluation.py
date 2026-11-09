from pathlib import Path

from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene


def test_manual_labels_and_summary(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    with TestClient(create_app(runtime)) as client:
        session = client.post("/api/sessions/start").json()
        frame = SimulatedScene().frame(100, 2.0)
        runtime.process(frame)
        client.post("/api/sessions/stop")
        frames = client.get("/api/datasets/frames", params={"session_id": session["id"]}).json()
        recorded = next(item for item in frames if item["frame_id"] == 100)
        assert recorded["label"] is None
        assert (
            client.get(f"/api/datasets/frame/{session['id']}/100/color").headers["content-type"]
            == "image/jpeg"
        )
        x, y = frame.true_center_px
        valid = {
            "session_id": session["id"],
            "frame_id": 100,
            "visible": True,
            "box": [x - 40, y - 48, 80, 96],
        }
        assert client.put("/api/datasets/labels", json=valid).status_code == 200
        assert (
            client.put("/api/datasets/labels", json={**valid, "box": [700, 0, 10, 10]}).status_code
            == 422
        )
        assert (
            client.put("/api/datasets/labels", json={**valid, "session_id": "../bad"}).status_code
            == 422
        )
        summary = client.get(
            "/api/experiments/summary", params={"session_id": session["id"]}
        ).json()
        assert summary["positive_frames"] == 1
        assert summary["detection_recall"] == 1.0
        assert summary["detection_recall_ci95"][0] < 1.0
        assert summary["unlabeled_frames"] >= 0
        export = client.get(f"/api/sessions/{session['id']}/export.csv")
        assert export.status_code == 200
        assert "host_receipt_monotonic_ns" in export.text
