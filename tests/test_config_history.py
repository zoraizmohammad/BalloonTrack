from pathlib import Path

from fastapi.testclient import TestClient

from balloontrack.api import create_app
from balloontrack.runtime import Runtime


def test_config_versions_and_rollback_disarm(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    with TestClient(create_app(runtime)) as client:
        assert client.post("/api/config/rollback").status_code == 409
        before = client.get("/api/config").json()
        changed = {**before, "threshold": 55}
        assert client.put("/api/config", json=changed).json() == changed
        history = client.get("/api/config/history").json()
        assert len(history) == 2
        assert history[0]["revision"] > history[1]["revision"]
        assert client.post("/api/config/rollback").json() == before
        assert client.get("/api/status").json()["controller"]["state"] == "DISARMED"
    restarted = Runtime(data_dir=tmp_path)
    assert restarted.config.model_dump() == before
