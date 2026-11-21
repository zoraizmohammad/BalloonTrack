from __future__ import annotations

from dataclasses import dataclass
import math

import cv2
import numpy as np

from balloontrack.perception import Detection


@dataclass(frozen=True)
class TrackEstimate:
    x_px: float
    y_px: float
    predicted_x_px: float
    predicted_y_px: float
    uncertainty_px: float
    state: str


class ImageTracker:
    def __init__(self, max_missing_s: float | None = None) -> None:
        self.filter = cv2.KalmanFilter(4, 2, 0, cv2.CV_32F)
        self.filter.measurementMatrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], np.float32)
        self.filter.measurementNoiseCov = np.eye(2, dtype=np.float32) * 25
        self.filter.errorCovPost = np.eye(4, dtype=np.float32) * 100
        self.filter.statePost = np.zeros((4, 1), dtype=np.float32)
        self.last_time_s: float | None = None
        self.missing_frames = 0
        self.max_missing_s = max_missing_s
        self.last_observation_s: float | None = None

    def reset(self) -> None:
        self.last_time_s = None
        self.missing_frames = 0
        self.last_observation_s = None

    def update(
        self, observation: Detection | None, time_s: float, horizon_ms: int
    ) -> TrackEstimate | None:
        if self.last_time_s is not None and time_s <= self.last_time_s:
            return self.estimate(horizon_ms, "duplicate")
        gap = 0 if self.last_time_s is None else time_s - self.last_time_s
        if gap > max(0.8, self.max_missing_s or 0):
            self.reset()
        if self.last_time_s is None:
            if observation is None:
                return None
            self.filter.statePost = np.array(
                [[observation.x_px], [observation.y_px], [0], [0]], np.float32
            )
            self.filter.errorCovPost = np.eye(4, dtype=np.float32) * 100
            self.last_time_s = time_s
            self.last_observation_s = time_s
            return self.estimate(horizon_ms, "acquiring")

        dt = max(0.001, gap)
        self.filter.transitionMatrix = np.array(
            [[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]], np.float32
        )
        self.filter.processNoiseCov = np.diag([4 * dt, 4 * dt, 16 * dt, 16 * dt]).astype(np.float32)
        predicted = self.filter.predict()
        self.last_time_s = time_s
        if observation is None:
            self.missing_frames += 1
            expired = (
                time_s - self.last_observation_s > self.max_missing_s
                if self.max_missing_s is not None and self.last_observation_s is not None
                else self.missing_frames > 8
            )
            if expired:
                self.reset()
                return None
            self.filter.statePost = self.filter.statePre.copy()
            self.filter.errorCovPost = self.filter.errorCovPre.copy()
            return self.estimate(horizon_ms, "predicted")
        residual = np.array(
            [observation.x_px - predicted[0, 0], observation.y_px - predicted[1, 0]],
            dtype=np.float64,
        )
        covariance = np.asarray(
            self.filter.errorCovPre[:2, :2] + self.filter.measurementNoiseCov, dtype=np.float64
        )
        distance = float(residual @ np.linalg.solve(covariance, residual))
        if distance > 25:
            self.missing_frames += 1
            if self.missing_frames >= 3:
                self.reset()
                self.filter.statePost = np.array(
                    [[observation.x_px], [observation.y_px], [0], [0]], np.float32
                )
                self.filter.errorCovPost = np.eye(4, dtype=np.float32) * 100
                self.last_time_s = time_s
                self.last_observation_s = time_s
                return self.estimate(horizon_ms, "reacquiring")
            self.filter.statePost = self.filter.statePre.copy()
            self.filter.errorCovPost = self.filter.errorCovPre.copy()
            return self.estimate(horizon_ms, "outlier")
        self.filter.correct(np.array([[observation.x_px], [observation.y_px]], np.float32))
        self.missing_frames = 0
        self.last_observation_s = time_s
        return self.estimate(horizon_ms, "measured")

    def estimate(self, horizon_ms: int, state: str) -> TrackEstimate | None:
        if self.last_time_s is None:
            return None
        vector = self.filter.statePost[:, 0]
        horizon_s = horizon_ms / 1000
        uncertainty = math.sqrt(max(0, float(np.trace(self.filter.errorCovPost[:2, :2]))))
        return TrackEstimate(
            float(vector[0]),
            float(vector[1]),
            float(vector[0] + vector[2] * horizon_s),
            float(vector[1] + vector[3] * horizon_s),
            uncertainty,
            state,
        )


class VisualSelection:
    """Associate image-space tracks and keep one selected ID until it expires."""

    def __init__(self) -> None:
        self.trackers: dict[int, ImageTracker] = {}
        self.selected_id: int | None = None
        self.next_id = 1
        self.last_state = "SEARCHING"

    def reset(self) -> None:
        self.trackers.clear()
        self.selected_id = None
        self.last_state = "SEARCHING"

    def update(
        self, detections: list[Detection], time_s: float, expiry_ms: int, horizon_ms: int
    ) -> tuple[
        Detection | None,
        TrackEstimate | None,
        str,
        list[tuple[int, Detection | None, TrackEstimate]],
        bool,
    ]:
        previous_selection = self.selected_id
        for track_id, tracker in list(self.trackers.items()):
            if (
                tracker.last_observation_s is not None
                and time_s - tracker.last_observation_s > expiry_ms / 1000
            ):
                del self.trackers[track_id]
        matches: dict[int, int] = {}
        used: set[int] = set()
        distances: list[tuple[float, int, int]] = []
        for track_id, tracker in self.trackers.items():
            elapsed_ms = max(0, round((time_s - (tracker.last_time_s or time_s)) * 1000))
            reference = tracker.estimate(elapsed_ms, "reference")
            if reference is None:
                continue
            for index, detection in enumerate(detections):
                distance = math.hypot(
                    detection.x_px - reference.predicted_x_px,
                    detection.y_px - reference.predicted_y_px,
                )
                if distance <= max(60, 3 * reference.uncertainty_px):
                    distances.append((distance, track_id, index))
        for _, track_id, index in sorted(distances):
            if track_id not in matches and index not in used:
                matches[track_id] = index
                used.add(index)
        views: list[tuple[int, Detection | None, TrackEstimate]] = []
        for track_id, tracker in list(self.trackers.items()):
            tracker.max_missing_s = expiry_ms / 1000
            matched_detection = detections[matches[track_id]] if track_id in matches else None
            estimate = tracker.update(matched_detection, time_s, horizon_ms)
            if estimate is None:
                del self.trackers[track_id]
            else:
                views.append((track_id, matched_detection, estimate))
        for index, detection in enumerate(detections):
            if index in used or len(self.trackers) >= 16:
                continue
            track_id = self.next_id
            self.next_id += 1
            tracker = ImageTracker(max_missing_s=expiry_ms / 1000)
            estimate = tracker.update(detection, time_s, horizon_ms)
            self.trackers[track_id] = tracker
            assert estimate is not None
            views.append((track_id, detection, estimate))
        if self.selected_id not in self.trackers:
            measured = [(track_id, item) for track_id, item, _ in views if item is not None]
            self.selected_id = (
                max(measured, key=lambda item: ((item[1].score or 0), item[1].area_px))[0]
                if measured
                else None
            )
        selected = next((item for item in views if item[0] == self.selected_id), None)
        choice = selected[1] if selected else None
        estimate = selected[2] if selected else None
        if estimate is None:
            state = "LOST" if self.last_state in ("TRACKING", "PREDICTED") else "SEARCHING"
        elif choice is None or estimate.state in ("outlier", "duplicate"):
            state = "PREDICTED"
        else:
            state = "TRACKING"
        self.last_state = state
        return choice, estimate, state, views, previous_selection != self.selected_id
