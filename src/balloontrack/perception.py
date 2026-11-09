from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from balloontrack.config import DetectorConfig


@dataclass(frozen=True)
class Detection:
    x_px: float
    y_px: float
    area_px: float


@dataclass(frozen=True)
class DetectionResult:
    target: Detection | None
    mask: np.ndarray
    rejected: tuple[str, ...]


def detect_dark_balloon(frame_bgr: np.ndarray, config: DetectorConfig) -> DetectionResult:
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, config.threshold, 255, cv2.THRESH_BINARY_INV)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates: list[Detection] = []
    rejected: list[str] = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if not config.min_area_px <= area <= config.max_area_px:
            rejected.append("area")
            continue
        perimeter = cv2.arcLength(contour, True)
        circularity = 4 * np.pi * area / (perimeter * perimeter) if perimeter else 0
        if circularity < 0.45:
            rejected.append("shape")
            continue
        moments = cv2.moments(contour)
        if moments["m00"] <= 0:
            rejected.append("empty")
            continue
        candidates.append(
            Detection(moments["m10"] / moments["m00"], moments["m01"] / moments["m00"], area)
        )
    selected = max(candidates, key=lambda item: item.area_px) if candidates else None
    if len(candidates) > 1:
        rejected.extend(["smaller candidate"] * (len(candidates) - 1))
    return DetectionResult(selected, mask, tuple(rejected))
