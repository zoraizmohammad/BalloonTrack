from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading

from balloontrack.config import DetectorConfig


class ConfigStore:
    def __init__(self, data_dir: Path) -> None:
        self.database = data_dir.resolve() / "config.db"
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS detector_revisions (
                    revision INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL, config_json TEXT NOT NULL
                )
            """
            )
            exists = connection.execute("SELECT 1 FROM detector_revisions LIMIT 1").fetchone()
            if not exists:
                connection.execute(
                    "INSERT INTO detector_revisions (created_at, config_json) VALUES (?, ?)",
                    (datetime.now(timezone.utc).isoformat(), DetectorConfig().model_dump_json()),
                )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=5)

    def current(self) -> DetectorConfig:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT config_json FROM detector_revisions ORDER BY revision DESC LIMIT 1"
            ).fetchone()
        return DetectorConfig.model_validate_json(row[0])

    def history(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT revision, created_at, config_json FROM detector_revisions ORDER BY revision DESC LIMIT 20"
            ).fetchall()
        return [
            {
                "revision": row[0],
                "created_at": row[1],
                "config": DetectorConfig.model_validate_json(row[2]).model_dump(),
            }
            for row in rows
        ]

    def save(self, config: DetectorConfig) -> DetectorConfig:
        with self.lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO detector_revisions (created_at, config_json) VALUES (?, ?)",
                (datetime.now(timezone.utc).isoformat(), config.model_dump_json()),
            )
        return config

    def rollback(self) -> DetectorConfig:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT config_json FROM detector_revisions ORDER BY revision DESC LIMIT 2"
            ).fetchall()
            if len(rows) < 2:
                raise ValueError("no previous detector revision")
            config = DetectorConfig.model_validate_json(rows[1][0])
            connection.execute(
                "INSERT INTO detector_revisions (created_at, config_json) VALUES (?, ?)",
                (datetime.now(timezone.utc).isoformat(), config.model_dump_json()),
            )
        return config
