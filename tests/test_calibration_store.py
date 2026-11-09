from pathlib import Path

from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.runtime import Runtime


def profile(profile_id: str) -> dict:
    return {
        "schema_version": 1,
        "profile_id": profile_id,
        "color": {
            "device_id": "uvc-unknown",
            "width_px": 640,
            "height_px": 480,
            "focal_x_px": 500,
            "focal_y_px": 500,
            "center_x_px": 320,
            "center_y_px": 240,
            "distortion": [0, 0, 0, 0],
        },
    }


def test_calibration_import_activation_and_rollback(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    with TestClient(create_app(runtime)) as client:
        assert client.get("/api/calibration/active").json() is None
        assert client.post("/api/calibration/profiles", json=profile("first")).status_code == 200
        assert client.post("/api/calibration/profiles", json=profile("first")).status_code == 409
        assert client.post("/api/calibration/profiles", json=profile("second")).status_code == 200
        assert client.post("/api/calibration/activate/first").status_code == 200
        assert client.post("/api/calibration/activate/second").status_code == 200
        assert client.post("/api/calibration/rollback").json()["profile_id"] == "first"
        assert client.get("/api/calibration/active").json()["profile_id"] == "first"
        assert client.get("/api/status").json()["controller"]["state"] == "DISARMED"
        bad = profile("bad")
        bad["color"]["focal_x_px"] = 0
        assert client.post("/api/calibration/profiles", json=bad).status_code == 422
