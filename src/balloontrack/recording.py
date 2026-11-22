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
from statistics import median
from dataclasses import dataclass

import cv2
import numpy as np

from balloontrack.simulation import SimulatedFrame


@dataclass(frozen=True)
class RecordedColorFrame:
    color_bgr: np.ndarray
    frame_id: int
    time_s: float


class SessionStore:
    SESSION_KEYS = (
        "id",
        "started_at",
        "ended_at",
        "frame_count",
        "mode",
        "schema_version",
        "dropped_frames",
        "config_hash",
        "calibration_profile_id",
        "calibration_hash",
        "code_commit",
        "clip_type",
    )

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
                    schema_version INTEGER NOT NULL DEFAULT 2,
                    dropped_frames INTEGER NOT NULL DEFAULT 0,
                    config_hash TEXT, calibration_profile_id TEXT,
                    calibration_hash TEXT, code_commit TEXT, clip_type TEXT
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
            columns = {row[1] for row in connection.execute("PRAGMA table_info(sessions)")}
            for name, definition in (
                ("dropped_frames", "INTEGER NOT NULL DEFAULT 0"),
                ("config_hash", "TEXT"),
                ("calibration_profile_id", "TEXT"),
                ("calibration_hash", "TEXT"),
                ("code_commit", "TEXT"),
                ("clip_type", "TEXT"),
            ):
                if name not in columns:
                    connection.execute(f"ALTER TABLE sessions ADD COLUMN {name} {definition}")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=5)

    def list_sessions(self) -> list[dict]:
        with self.lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT id, started_at, ended_at, frame_count, mode, schema_version, dropped_frames, config_hash, calibration_profile_id, calibration_hash, code_commit, clip_type FROM sessions ORDER BY started_at DESC"
            ).fetchall()
        return [dict(zip(self.SESSION_KEYS, row)) for row in rows]

    def session_mode(self, session_id: str) -> str:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            row = connection.execute(
                "SELECT mode FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
        if row is None:
            raise ValueError("unknown session")
        return str(row[0])

    def start(
        self,
        mode: str,
        config_hash: str | None = None,
        calibration_profile_id: str | None = None,
        calibration_hash: str | None = None,
        code_commit: str | None = None,
        *,
        clip_type: str | None = None,
    ) -> dict:
        with self.lock:
            if self.active_id is not None:
                raise ValueError("a session is already recording")
            session_id = uuid.uuid4().hex
            started_at = datetime.now(timezone.utc).isoformat()
            schema_version = 3 if mode == "camera" else 2
            (self.root / session_id).mkdir()
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO sessions (id, started_at, mode, schema_version, config_hash, calibration_profile_id, calibration_hash, code_commit, clip_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        started_at,
                        mode,
                        schema_version,
                        config_hash,
                        calibration_profile_id,
                        calibration_hash,
                        code_commit,
                        clip_type,
                    ),
                )
            self.active_id = session_id
        return {
            "id": session_id,
            "started_at": started_at,
            "ended_at": None,
            "frame_count": 0,
            "mode": mode,
            "schema_version": schema_version,
            "dropped_frames": 0,
            "config_hash": config_hash,
            "calibration_profile_id": calibration_profile_id,
            "calibration_hash": calibration_hash,
            "code_commit": code_commit,
            "clip_type": clip_type,
        }

    def stop(self, dropped_frames: int = 0) -> dict:
        with self.lock:
            if self.active_id is None:
                raise ValueError("no session is recording")
            session_id = self.active_id
            ended_at = datetime.now(timezone.utc).isoformat()
            with self._connect() as connection:
                connection.execute(
                    "UPDATE sessions SET ended_at=?, dropped_frames=? WHERE id=?",
                    (ended_at, dropped_frames, session_id),
                )
                row = connection.execute(
                    "SELECT id, started_at, ended_at, frame_count, mode, schema_version, dropped_frames, config_hash, calibration_profile_id, calibration_hash, code_commit, clip_type FROM sessions WHERE id=?",
                    (session_id,),
                ).fetchone()
            self.active_id = None
        return dict(zip(self.SESSION_KEYS, row))

    def append(
        self, frame: SimulatedFrame | RecordedColorFrame, receipt_ns: int, target: dict | None
    ) -> None:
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
                depth_name = ""
                if isinstance(frame, SimulatedFrame):
                    np.savez_compressed(depth_file, depth_m=frame.depth_m, valid=frame.depth_valid)
                    depth_name = depth_file.name
                connection.execute(
                    "INSERT INTO frames VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        frame.frame_id,
                        frame.time_s,
                        receipt_ns,
                        json.dumps(target) if target else None,
                        color_file.name,
                        depth_name,
                    ),
                )
                connection.execute(
                    "UPDATE sessions SET frame_count=frame_count+1 WHERE id=?", (session_id,)
                )

    def replay_frames(self, session_id: str) -> Iterator[SimulatedFrame]:
        rows = self.replay_index(session_id)

        def read_frames() -> Iterator[SimulatedFrame]:
            for row in rows:
                yield self.load_replay_frame(session_id, row)

        return read_frames()

    def replay_index(self, session_id: str) -> list[tuple[int, float, str, str]]:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT frame_id, time_s, color_file, depth_file FROM frames WHERE session_id=? ORDER BY frame_id",
                (session_id,),
            ).fetchall()
        if not rows:
            raise ValueError("session has no frames")
        return rows

    def load_replay_frame(
        self, session_id: str, row: tuple[int, float, str, str]
    ) -> SimulatedFrame:
        self._validate_session_id(session_id)
        frame_id, time_s, color_name, depth_name = row
        directory = self.root / session_id
        color = cv2.imdecode(
            np.frombuffer((directory / color_name).read_bytes(), np.uint8), cv2.IMREAD_COLOR
        )
        if color is None:
            raise ValueError("recorded color frame is unreadable")
        if depth_name:
            with np.load(directory / depth_name) as depth:
                depth_m, valid = depth["depth_m"], depth["valid"]
        else:
            depth_m = np.empty((0, 0), np.float32)
            valid = np.empty((0, 0), bool)
        return SimulatedFrame(color, depth_m, valid, frame_id, time_s, (float("nan"), float("nan")))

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

    def timeline(self, session_id: str) -> dict:
        self._validate_session_id(session_id)
        with self._connect() as connection:
            session = connection.execute(
                "SELECT dropped_frames FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            if session is None:
                raise ValueError("session not found")
            rows = connection.execute(
                "SELECT frame_id, time_s FROM frames WHERE session_id=? ORDER BY frame_id",
                (session_id,),
            ).fetchall()
        intervals = [
            next_time - time_s
            for (_, time_s), (_, next_time) in zip(rows, rows[1:])
            if next_time > time_s
        ]
        nominal_interval_s = median(intervals) if intervals else None
        gap_threshold_s = max(0.15, 2.5 * nominal_interval_s) if nominal_interval_s else 0.15
        gaps: list[dict] = []
        for (frame_id, time_s), (next_id, next_time) in zip(rows, rows[1:]):
            source_gap_s = next_time - time_s
            missing_frames = max(0, next_id - frame_id - 1)
            if missing_frames or source_gap_s > gap_threshold_s or source_gap_s <= 0:
                gaps.append(
                    {
                        "after_frame_id": frame_id,
                        "before_frame_id": next_id,
                        "missing_frame_ids": missing_frames,
                        "source_gap_s": source_gap_s,
                        "reason": (
                            "nonmonotonic_source_time"
                            if source_gap_s <= 0
                            else "missing_frames" if missing_frames else "source_time_gap"
                        ),
                    }
                )
        return {
            "session_id": session_id,
            "frame_count": len(rows),
            "dropped_recording_frames": session[0],
            "nominal_source_interval_s": nominal_interval_s,
            "gap_count": len(gaps),
            "gaps": gaps[:200],
            "gaps_truncated": len(gaps) > 200,
        }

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
            session = connection.execute(
                "SELECT mode, schema_version, config_hash, calibration_profile_id, calibration_hash, code_commit FROM sessions WHERE id=?",
                (session_id,),
            ).fetchone()
            if session is None:
                raise ValueError("session not found")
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
                "session_mode",
                "recording_schema_version",
                "detector_config_sha256",
                "calibration_profile_id",
                "calibration_sha256",
                "code_commit",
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
                    *session,
                )
            )
        return output.getvalue()
