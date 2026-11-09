from __future__ import annotations

from statistics import median
import math


def wilson_interval(successes: int, trials: int) -> tuple[float, float] | None:
    if trials == 0:
        return None
    z = 1.96
    proportion = successes / trials
    denominator = 1 + z * z / trials
    center = (proportion + z * z / (2 * trials)) / denominator
    radius = (
        z
        * math.sqrt(proportion * (1 - proportion) / trials + z * z / (4 * trials * trials))
        / denominator
    )
    return max(0.0, center - radius), min(1.0, center + radius)


def summarize_labeled_frames(frames: list[dict]) -> dict:
    positives = negatives = detected_positives = false_positives = 0
    errors_px: list[float] = []
    for frame in frames:
        label = frame["label"]
        if label is None:
            continue
        detection = frame["detected"]
        if label["visible"]:
            positives += 1
            if detection is not None:
                detected_positives += 1
                x, y, width, height = label["box"]
                errors_px.append(
                    (
                        (detection["x_px"] - x - width / 2) ** 2
                        + (detection["y_px"] - y - height / 2) ** 2
                    )
                    ** 0.5
                )
        else:
            negatives += 1
            if detection is not None:
                false_positives += 1
    return {
        "labeled_frames": positives + negatives,
        "unlabeled_frames": len(frames) - positives - negatives,
        "positive_frames": positives,
        "negative_frames": negatives,
        "detection_recall": detected_positives / positives if positives else None,
        "detection_recall_ci95": wilson_interval(detected_positives, positives),
        "false_positive_rate": false_positives / negatives if negatives else None,
        "false_positive_rate_ci95": wilson_interval(false_positives, negatives),
        "median_localization_error_px": median(errors_px) if errors_px else None,
        "source": "manual labels on recorded frames; synthetic if session mode was simulation",
    }
