from pathlib import Path
import sqlite3
import csv
from io import StringIO

from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedScene


def test_existing_session_database_gains_drop_counter(tmp_path: Path) -> None:
    database = tmp_path / "sessions.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT,
                frame_count INTEGER NOT NULL DEFAULT 0, mode TEXT NOT NULL,
                schema_version INTEGER NOT NULL DEFAULT 1
            )
        """
        )
        connection.execute(
            "INSERT INTO sessions (id, started_at, mode) VALUES (?, ?, ?)",
            ("existing", "2026-11-08T00:00:00Z", "simulation"),
        )
    sessions = SessionStore(tmp_path).list_sessions()
    assert sessions[0]["id"] == "existing"
    assert sessions[0]["dropped_frames"] == 0
    assert sessions[0]["config_hash"] is None


def test_csv_carries_recording_provenance(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    session = store.start(
        "simulation", "config-digest", "color-profile", "calibration-digest", "code-revision"
    )
    store.append(SimulatedScene().frame(1, 0.1), 123, None)
    store.stop()
    rows = list(csv.DictReader(StringIO(store.export_csv(session["id"]))))
    assert len(rows) == 1
    assert rows[0]["session_mode"] == "simulation"
    assert rows[0]["detector_config_sha256"] == "config-digest"
    assert rows[0]["calibration_profile_id"] == "color-profile"
    assert rows[0]["calibration_sha256"] == "calibration-digest"
    assert rows[0]["code_commit"] == "code-revision"
