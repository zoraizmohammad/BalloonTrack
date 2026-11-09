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
    def __init__(self) -> None:
        self.filter = cv2.KalmanFilter(4, 2, 0, cv2.CV_32F)
        self.filter.measurementMatrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], np.float32)
        self.filter.measurementNoiseCov = np.eye(2, dtype=np.float32) * 25
        self.filter.errorCovPost = np.eye(4, dtype=np.float32) * 100
        self.filter.statePost = np.zeros((4, 1), dtype=np.float32)
        self.last_time_s: float | None = None
        self.missing_frames = 0

    def reset(self) -> None:
        self.last_time_s = None
        self.missing_frames = 0

    def update(
        self, observation: Detection | None, time_s: float, horizon_ms: int
    ) -> TrackEstimate | None:
        if self.last_time_s is not None and time_s <= self.last_time_s:
            return self.estimate(horizon_ms, "duplicate")
        gap = 0 if self.last_time_s is None else time_s - self.last_time_s
        if gap > 0.8:
            self.reset()
        if self.last_time_s is None:
            if observation is None:
                return None
            self.filter.statePost = np.array(
                [[observation.x_px], [observation.y_px], [0], [0]], np.float32
            )
            self.filter.errorCovPost = np.eye(4, dtype=np.float32) * 100
            self.last_time_s = time_s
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
            if self.missing_frames > 8:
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
                return self.estimate(horizon_ms, "reacquiring")
            self.filter.statePost = self.filter.statePre.copy()
            self.filter.errorCovPost = self.filter.errorCovPre.copy()
            return self.estimate(horizon_ms, "outlier")
        self.filter.correct(np.array([[observation.x_px], [observation.y_px]], np.float32))
        self.missing_frames = 0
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
