from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
import uuid
from collections.abc import Iterator
import csv
from io import StringIO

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
            connection.executescript(
                """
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
                CREATE TABLE IF NOT EXISTS labels (
                    session_id TEXT NOT NULL, frame_id INTEGER NOT NULL,
                    visible INTEGER NOT NULL, box_json TEXT, reviewed_at TEXT NOT NULL,
                    PRIMARY KEY (session_id, frame_id),
                    FOREIGN KEY (session_id, frame_id) REFERENCES frames (session_id, frame_id)
                );
            """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=5)

    def list_sessions(self) -> list[dict]:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT id, started_at, ended_at, frame_count, mode FROM sessions ORDER BY started_at DESC"
            ).fetchall()
        return [
            dict(zip(("id", "started_at", "ended_at", "frame_count", "mode"), row)) for row in rows
        ]

    def start(self, mode: str) -> dict:
        with self.lock:
            if self.active_id is not None:
                raise ValueError("a session is already recording")
            session_id = uuid.uuid4().hex
            started_at = datetime.now(timezone.utc).isoformat()
            (self.root / session_id).mkdir()
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO sessions (id, started_at, mode) VALUES (?, ?, ?)",
                    (session_id, started_at, mode),
                )
            self.active_id = session_id
        return {
            "id": session_id,
            "started_at": started_at,
            "ended_at": None,
            "frame_count": 0,
            "mode": mode,
        }

    def stop(self) -> dict:
        with self.lock:
            if self.active_id is None:
                raise ValueError("no session is recording")
            session_id = self.active_id
            ended_at = datetime.now(timezone.utc).isoformat()
            with self._connect() as connection:
                connection.execute(
                    "UPDATE sessions SET ended_at=? WHERE id=?", (ended_at, session_id)
                )
                row = connection.execute(
                    "SELECT id, started_at, ended_at, frame_count, mode FROM sessions WHERE id=?",
                    (session_id,),
                ).fetchone()
            self.active_id = None
        return dict(zip(("id", "started_at", "ended_at", "frame_count", "mode"), row))

    def append(self, frame: SimulatedFrame, receipt_ns: int, target: dict | None) -> None:
        with self.lock:
            session_id = self.active_id
            if session_id is None:
                return
            with self._connect() as connection:
                count = connection.execute(
                    "SELECT frame_count FROM sessions WHERE id=?", (session_id,)
                ).fetchone()[0]
                if count >= self.max_frames:
                    self.active_id = None
                    connection.execute(
                        "UPDATE sessions SET ended_at=? WHERE id=?",
                        (datetime.now(timezone.utc).isoformat(), session_id),
                    )
                    return
                filename = f"{frame.frame_id:08d}"
                directory = self.root / session_id
                color_file = directory / f"{filename}.jpg"
                depth_file = directory / f"{filename}.npz"
                encoded = cv2.imencode(".jpg", frame.color_bgr, [cv2.IMWRITE_JPEG_QUALITY, 75])[1]
                color_file.write_bytes(encoded.tobytes())
                np.savez_compressed(depth_file, depth_m=frame.depth_m, valid=frame.depth_valid)
                connection.execute(
                    "INSERT INTO frames VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        frame.frame_id,
                        frame.time_s,
                        receipt_ns,
                        json.dumps(target) if target else None,
                        color_file.name,
                        depth_file.name,
                    ),
                )
                connection.execute(
                    "UPDATE sessions SET frame_count=frame_count+1 WHERE id=?", (session_id,)
                )

    def replay_frames(self, session_id: str) -> Iterator[SimulatedFrame]:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT frame_id, time_s, color_file, depth_file FROM frames WHERE session_id=? ORDER BY frame_id",
                (session_id,),
            ).fetchall()
        if not rows:
            raise ValueError("session has no frames")

        def read_frames() -> Iterator[SimulatedFrame]:
            for frame_id, time_s, color_name, depth_name in rows:
                directory = self.root / session_id
                color = cv2.imdecode(
                    np.frombuffer((directory / color_name).read_bytes(), np.uint8), cv2.IMREAD_COLOR
                )
                if color is None:
                    raise ValueError("recorded color frame is unreadable")
                with np.load(directory / depth_name) as depth:
                    yield SimulatedFrame(
                        color,
                        depth["depth_m"],
                        depth["valid"],
                        frame_id,
                        time_s,
                        (float("nan"), float("nan")),
                    )

        return read_frames()

    @staticmethod
    def _validate_session_id(session_id: str) -> None:
        if len(session_id) != 32 or any(char not in "0123456789abcdef" for char in session_id):
            raise ValueError("invalid session ID")

    def list_frames(self, session_id: str) -> list[dict]:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT f.frame_id, f.time_s, f.target_json, l.visible, l.box_json
                FROM frames f LEFT JOIN labels l USING (session_id, frame_id)
                WHERE f.session_id=? ORDER BY f.frame_id
            """,
                (session_id,),
            ).fetchall()
        return [
            {
                "frame_id": row[0],
                "time_s": row[1],
                "detected": json.loads(row[2]) if row[2] else None,
                "label": (
                    None
                    if row[3] is None
                    else {"visible": bool(row[3]), "box": json.loads(row[4]) if row[4] else None}
                ),
            }
            for row in rows
        ]

    def color_path(self, session_id: str, frame_id: int) -> Path:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            row = connection.execute(
                "SELECT color_file FROM frames WHERE session_id=? AND frame_id=?",
                (session_id, frame_id),
            ).fetchone()
        if row is None:
            raise ValueError("frame not found")
        return self.root / session_id / row[0]

    def set_label(
        self,
        session_id: str,
        frame_id: int,
        visible: bool,
        box: tuple[float, float, float, float] | None,
    ) -> dict:
        path = self.color_path(session_id, frame_id)
        image = cv2.imread(str(path))
        if image is None:
            raise ValueError("recorded frame is unreadable")
        if visible != (box is not None):
            raise ValueError("visible labels require a box; negative labels cannot have one")
        if box is not None:
            x, y, width, height = box
            if (
                width <= 0
                or height <= 0
                or x < 0
                or y < 0
                or x + width > image.shape[1]
                or y + height > image.shape[0]
            ):
                raise ValueError("box exceeds frame bounds")
        reviewed_at = datetime.now(timezone.utc).isoformat()
        with self.lock, self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO labels VALUES (?, ?, ?, ?, ?)",
                (session_id, frame_id, int(visible), json.dumps(box) if box else None, reviewed_at),
            )
        return {"visible": visible, "box": box, "reviewed_at": reviewed_at}

    def export_csv(self, session_id: str) -> str:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT f.frame_id, f.time_s, f.receipt_ns, f.target_json, l.visible, l.box_json
                FROM frames f LEFT JOIN labels l USING (session_id, frame_id)
                WHERE f.session_id=? ORDER BY f.frame_id
            """,
                (session_id,),
            ).fetchall()
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(
            (
                "frame_id",
                "source_time_s",
                "host_receipt_monotonic_ns",
                "detected_x_px",
                "detected_y_px",
                "manual_visible",
                "manual_box_xywh",
            )
        )
        for frame_id, time_s, receipt_ns, target_json, visible, box_json in rows:
            target = json.loads(target_json) if target_json else None
            writer.writerow(
                (
                    frame_id,
                    time_s,
                    receipt_ns,
                    target["x_px"] if target else "",
                    target["y_px"] if target else "",
                    "" if visible is None else visible,
                    box_json or "",
                )
            )
        return output.getvalue()
