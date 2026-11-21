from __future__ import annotations

from statistics import median

import cv2
import numpy as np

from balloontrack.config import DetectorConfig
from balloontrack.perception import detect_dark_balloon
from balloontrack.recording import SessionStore
from balloontrack.tracking import ImageTracker


def _error_summary(errors: list[float]) -> dict:
    return {
        "count": len(errors),
        "median_error_px": median(errors) if errors else None,
        "p95_error_px": float(np.percentile(errors, 95)) if errors else None,
    }


def compare_image_space_baselines(
    store: SessionStore, session_id: str, config: DetectorConfig, max_label_skew_s: float = 0.05
) -> dict:
    if store.session_mode(session_id) == "camera":
        raise ValueError("simulation detector comparison is unavailable for camera-only recordings")
    frames = store.list_frames(session_id)
    if max_label_skew_s <= 0:
        raise ValueError("label skew bound must be positive")
    labeled_positions = []
    for frame in frames:
        label = frame["label"]
        if label and label["visible"]:
            x, y, width, height = label["box"]
            labeled_positions.append((frame["time_s"], x + width / 2, y + height / 2))
    tracker = ImageTracker()
    errors: dict[str, list[float]] = {"latest": [], "filtered": [], "predicted": []}
    for frame in frames:
        image = cv2.imread(str(store.color_path(session_id, frame["frame_id"])))
        if image is None:
            raise ValueError("recorded color frame is unreadable")
        observation = detect_dark_balloon(image, config).target
        estimate = tracker.update(observation, frame["time_s"], config.prediction_ms)
        if not labeled_positions:
            continue
        future_time = frame["time_s"] + config.prediction_ms / 1000
        label_time, truth_x, truth_y = min(
            labeled_positions, key=lambda item: abs(item[0] - future_time)
        )
        if abs(label_time - future_time) > max_label_skew_s:
            continue
        if observation is not None:
            errors["latest"].append(
                float(np.hypot(observation.x_px - truth_x, observation.y_px - truth_y))
            )
        if estimate is not None and estimate.state in ("acquiring", "measured", "reacquiring"):
            errors["filtered"].append(
                float(np.hypot(estimate.x_px - truth_x, estimate.y_px - truth_y))
            )
            errors["predicted"].append(
                float(
                    np.hypot(estimate.predicted_x_px - truth_x, estimate.predicted_y_px - truth_y)
                )
            )
    return {
        "source": "offline future-position what-if on manual labels; image pixels, no physical outcome",
        "frame_count": len(frames),
        "labeled_visible_frames": len(labeled_positions),
        "prediction_horizon_ms": config.prediction_ms,
        "maximum_label_skew_ms": max_label_skew_s * 1000,
        "config": config.model_dump(),
        **{name: _error_summary(values) for name, values in errors.items()},
    }
