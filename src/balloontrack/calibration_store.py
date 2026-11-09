from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading

from balloontrack.calibration import CalibrationProfile


class CalibrationStore:
    def __init__(self, data_dir: Path) -> None:
        self.database = data_dir.resolve() / "calibration.db"
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    profile_id TEXT PRIMARY KEY, profile_json TEXT NOT NULL,
                    imported_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS activations (
                    revision INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL, activated_at TEXT NOT NULL
                );
            """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=5)

    def import_profile(self, profile: CalibrationProfile) -> dict:
        with self.lock, self._connect() as connection:
            existing = connection.execute(
                "SELECT 1 FROM profiles WHERE profile_id=?", (profile.profile_id,)
            ).fetchone()
            if existing:
                raise ValueError("profile ID already exists; use a new immutable version")
            imported_at = datetime.now(timezone.utc).isoformat()
            connection.execute(
                "INSERT INTO profiles VALUES (?, ?, ?)",
                (profile.profile_id, profile.model_dump_json(), imported_at),
            )
        return {"profile_id": profile.profile_id, "imported_at": imported_at, "active": False}

    def list_profiles(self) -> list[dict]:
        with self._connect() as connection:
            active = connection.execute(
                "SELECT profile_id FROM activations ORDER BY revision DESC LIMIT 1"
            ).fetchone()
            rows = connection.execute(
                "SELECT profile_id, imported_at FROM profiles ORDER BY imported_at DESC"
            ).fetchall()
        return [
            {
                "profile_id": row[0],
                "imported_at": row[1],
                "active": bool(active and row[0] == active[0]),
            }
            for row in rows
        ]

    def get(self, profile_id: str) -> CalibrationProfile:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT profile_json FROM profiles WHERE profile_id=?", (profile_id,)
            ).fetchone()
        if row is None:
            raise ValueError("unknown profile")
        return CalibrationProfile.model_validate_json(row[0])

    def active(self) -> CalibrationProfile | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT profile_id FROM activations ORDER BY revision DESC LIMIT 1"
            ).fetchone()
        return self.get(row[0]) if row else None

    def activate(self, profile_id: str) -> CalibrationProfile:
        profile = self.get(profile_id)
        with self.lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO activations (profile_id, activated_at) VALUES (?, ?)",
                (profile_id, datetime.now(timezone.utc).isoformat()),
            )
        return profile

    def rollback(self) -> CalibrationProfile:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT profile_id FROM activations ORDER BY revision DESC LIMIT 2"
            ).fetchall()
            if len(rows) < 2:
                raise ValueError("no previous activation")
            previous = rows[1][0]
            connection.execute(
                "INSERT INTO activations (profile_id, activated_at) VALUES (?, ?)",
                (previous, datetime.now(timezone.utc).isoformat()),
            )
        return self.get(previous)
