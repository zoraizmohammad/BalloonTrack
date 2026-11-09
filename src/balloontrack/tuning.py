from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2

from balloontrack.config import DetectorConfig
from balloontrack.perception import detect_dark_balloon
from balloontrack.recording import SessionStore


@dataclass(frozen=True)
class Evaluation:
    labeled_frames: int
    positives: int
    negatives: int
    true_positives: int
    false_positives: int

    @property
    def recall(self) -> float | None:
        return self.true_positives / self.positives if self.positives else None

    @property
    def false_positive_rate(self) -> float | None:
        return self.false_positives / self.negatives if self.negatives else None

    def as_dict(self) -> dict:
        return {
            "labeled_frames": self.labeled_frames,
            "positive_frames": self.positives,
            "negative_frames": self.negatives,
            "detection_recall": self.recall,
            "false_positive_rate": self.false_positive_rate,
        }


def evaluate_detector(
    store: SessionStore, session_ids: list[str], config: DetectorConfig
) -> Evaluation:
    positives = negatives = true_positives = false_positives = 0
    for session_id in session_ids:
        for frame in store.list_frames(session_id):
            label = frame["label"]
            if label is None:
                continue
            path = store.color_path(session_id, frame["frame_id"])
            image = cv2.imread(str(path))
            if image is None:
                raise ValueError(f"unreadable frame {session_id}/{frame['frame_id']}")
            detection = detect_dark_balloon(image, config).target
            if label["visible"]:
                positives += 1
                if detection is not None:
                    x, y, width, height = label["box"]
                    true_positives += int(
                        x <= detection.x_px <= x + width and y <= detection.y_px <= y + height
                    )
            else:
                negatives += 1
                false_positives += int(detection is not None)
    return Evaluation(positives + negatives, positives, negatives, true_positives, false_positives)


def tune_thresholds(
    store: SessionStore,
    train_ids: list[str],
    heldout_ids: list[str],
    thresholds: list[int],
    base: DetectorConfig,
) -> dict:
    if not train_ids or not heldout_ids or set(train_ids) & set(heldout_ids):
        raise ValueError("train and held-out sessions must be nonempty and disjoint")
    candidates = []
    for threshold in thresholds:
        config = base.model_copy(update={"threshold": threshold})
        config = DetectorConfig.model_validate(config.model_dump())
        result = evaluate_detector(store, train_ids, config)
        if result.positives == 0 or result.negatives == 0:
            raise ValueError("training labels require positive and negative frames")
        assert result.recall is not None and result.false_positive_rate is not None
        candidates.append((result.recall - result.false_positive_rate, -threshold, config, result))
    if not candidates:
        raise ValueError("no thresholds supplied")
    _, _, selected, train_result = max(candidates, key=lambda item: (item[0], item[1]))
    heldout_result = evaluate_detector(store, heldout_ids, selected)
    return {
        "selected_config": selected.model_dump(),
        "train_session_ids": train_ids,
        "heldout_session_ids": heldout_ids,
        "train": train_result.as_dict(),
        "heldout": heldout_result.as_dict(),
        "note": "Offline threshold search on manual labels; no live profile was changed.",
    }
