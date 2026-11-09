from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
import uuid

import cv2
import numpy as np

from balloontrack.simulation import SimulatedFrame


class SessionStore:
    def __init__(self, root: Path, max_frames: int = 9000) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "sessions.db"
        self.max_frames = max_frames
        self.active_id: str | None = None
        self.lock = threading.Lock()
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT,
                    frame_count INTEGER NOT NULL DEFAULT 0, mode TEXT NOT NULL,
                    schema_version INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS frames (
                    session_id TEXT NOT NULL, frame_id INTEGER NOT NULL, time_s REAL NOT NULL,
                    receipt_ns INTEGER NOT NULL, target_json TEXT, color_file TEXT NOT NULL,
                    depth_file TEXT NOT NULL, PRIMARY KEY (session_id, frame_id)
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=5)

    def list_sessions(self) -> list[dict]:
        with self.lock, self._connect() as connection:
            rows = connection.execute("SELECT id, started_at, ended_at, frame_count FROM sessions ORDER BY started_at DESC").fetchall()
        return [dict(zip(("id", "started_at", "ended_at", "frame_count"), row)) for row in rows]

    def start(self, mode: str) -> dict:
        with self.lock:
            if self.active_id is not None:
                raise ValueError("a session is already recording")
            session_id = uuid.uuid4().hex
            started_at = datetime.now(timezone.utc).isoformat()
            (self.root / session_id).mkdir()
            with self._connect() as connection:
                connection.execute("INSERT INTO sessions (id, started_at, mode) VALUES (?, ?, ?)", (session_id, started_at, mode))
            self.active_id = session_id
        return {"id": session_id, "started_at": started_at, "ended_at": None, "frame_count": 0}

    def stop(self) -> dict:
        with self.lock:
            if self.active_id is None:
                raise ValueError("no session is recording")
            session_id = self.active_id
            ended_at = datetime.now(timezone.utc).isoformat()
            with self._connect() as connection:
                connection.execute("UPDATE sessions SET ended_at=? WHERE id=?", (ended_at, session_id))
                row = connection.execute("SELECT id, started_at, ended_at, frame_count FROM sessions WHERE id=?", (session_id,)).fetchone()
            self.active_id = None
        return dict(zip(("id", "started_at", "ended_at", "frame_count"), row))

    def append(self, frame: SimulatedFrame, receipt_ns: int, target: dict | None) -> None:
        with self.lock:
            session_id = self.active_id
            if session_id is None:
                return
            with self._connect() as connection:
                count = connection.execute("SELECT frame_count FROM sessions WHERE id=?", (session_id,)).fetchone()[0]
                if count >= self.max_frames:
                    self.active_id = None
                    connection.execute("UPDATE sessions SET ended_at=? WHERE id=?", (datetime.now(timezone.utc).isoformat(), session_id))
                    return
                filename = f"{frame.frame_id:08d}"
                directory = self.root / session_id
                color_file = directory / f"{filename}.jpg"
                depth_file = directory / f"{filename}.npz"
                encoded = cv2.imencode(".jpg", frame.color_bgr, [cv2.IMWRITE_JPEG_QUALITY, 75])[1]
                color_file.write_bytes(encoded.tobytes())
                np.savez_compressed(depth_file, depth_m=frame.depth_m, valid=frame.depth_valid)
                connection.execute("INSERT INTO frames VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    session_id, frame.frame_id, frame.time_s, receipt_ns,
                    json.dumps(target) if target else None, color_file.name, depth_file.name,
                ))
                connection.execute("UPDATE sessions SET frame_count=frame_count+1 WHERE id=?", (session_id,))

    def replay_frames(self, session_id: str) -> list[SimulatedFrame]:
        if not session_id or any(char not in "0123456789abcdef" for char in session_id) or len(session_id) != 32:
            raise ValueError("invalid session ID")
        with self._connect() as connection:
            rows = connection.execute("SELECT frame_id, time_s, color_file, depth_file FROM frames WHERE session_id=? ORDER BY frame_id", (session_id,)).fetchall()
        if not rows:
            raise ValueError("session has no frames")
        frames = []
        for frame_id, time_s, color_name, depth_name in rows:
            directory = self.root / session_id
            color = cv2.imdecode(np.frombuffer((directory / color_name).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            with np.load(directory / depth_name) as depth:
                frames.append(SimulatedFrame(color, depth["depth_m"], depth["valid"], frame_id, time_s, (float("nan"), float("nan"))))
        return frames
