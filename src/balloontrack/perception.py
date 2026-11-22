from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from balloontrack.config import DetectorConfig


@dataclass(frozen=True)
class Detection:
    x_px: float
    y_px: float
    area_px: float
    box_xywh: tuple[float, float, float, float] | None = None
    score: float | None = None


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


class RedContourDetector:
    """Find rounded red regions for a controlled camera-only demo."""

    def detect(self, image_bgr: np.ndarray, config: DetectorConfig) -> list[Detection]:
        height, width = image_bgr.shape[:2]
        roi_x, roi_y, roi_width, roi_height = config.roi or (0, 0, 1, 1)
        left, top = int(roi_x * width), int(roi_y * height)
        right = max(left + 1, round((roi_x + roi_width) * width))
        bottom = max(top + 1, round((roi_y + roi_height) * height))
        hsv = cv2.cvtColor(image_bgr[top:bottom, left:right], cv2.COLOR_BGR2HSV)
        low_red = cv2.inRange(hsv, np.array([0, 90, 55]), np.array([12, 255, 255]))
        high_red = cv2.inRange(hsv, np.array([165, 90, 55]), np.array([179, 255, 255]))
        mask = cv2.bitwise_or(low_red, high_red)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: list[Detection] = []
        for contour in contours:
            x, y, box_width, box_height = cv2.boundingRect(contour)
            if min(box_width, box_height) < config.min_visual_size_px:
                continue
            if min(box_width, box_height) / max(box_width, box_height) < 0.55:
                continue
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)
            if perimeter <= 0 or 4 * np.pi * area / perimeter**2 < 0.55:
                continue
            if area / (box_width * box_height) > 0.88:
                continue
            moments = cv2.moments(contour)
            detections.append(
                Detection(
                    x_px=left + moments["m10"] / area,
                    y_px=top + moments["m01"] / area,
                    area_px=area,
                    box_xywh=(float(left + x), float(top + y), float(box_width), float(box_height)),
                )
            )
        return detections


class BalloonModel:
    """OpenCV DNN adapter for an exported YOLOv8/11 ONNX xywh output."""

    def __init__(self, weights: Path, metadata: Path) -> None:
        details = json.loads(metadata.read_text(encoding="utf-8"))
        names = details.get("class_names")
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError("model metadata must contain class_names")
        matches = [index for index, name in enumerate(names) if name.strip().lower() == "balloon"]
        if len(matches) != 1:
            raise ValueError("model metadata must contain exactly one balloon class")
        if (
            details.get("format") != "yolov8_onnx_xywh"
            or not isinstance(details.get("license"), str)
            or not details["license"].strip()
            or not isinstance(details.get("source"), str)
            or not details["source"].strip()
        ):
            raise ValueError("model metadata needs yolov8_onnx_xywh format, license and source")
        size = details.get("input_size_px")
        if not isinstance(size, int) or not 160 <= size <= 1280 or size % 32:
            raise ValueError("model input_size_px must be a multiple of 32 from 160 to 1280")
        self.class_names = names
        self.balloon_index = matches[0]
        self.input_size_px = size
        self.license = details["license"]
        self.source = details["source"]
        with weights.open("rb") as stream:
            self.weights_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        self.net = cv2.dnn.readNetFromONNX(str(weights))

    def detect(self, image_bgr: np.ndarray, config: DetectorConfig) -> list[Detection]:
        height, width = image_bgr.shape[:2]
        roi_x, roi_y, roi_width, roi_height = 0, 0, width, height
        if config.roi is not None:
            x, y, w, h = config.roi
            roi_x, roi_y = int(x * width), int(y * height)
            roi_width, roi_height = max(1, int(w * width)), max(1, int(h * height))
            roi_width = min(roi_width, width - roi_x)
            roi_height = min(roi_height, height - roi_y)
        crop = image_bgr[roi_y : roi_y + roi_height, roi_x : roi_x + roi_width]
        scale = min(self.input_size_px / roi_width, self.input_size_px / roi_height)
        resized_width, resized_height = round(roi_width * scale), round(roi_height * scale)
        resized = cv2.resize(crop, (resized_width, resized_height))
        left = (self.input_size_px - resized_width) // 2
        top = (self.input_size_px - resized_height) // 2
        canvas = np.full((self.input_size_px, self.input_size_px, 3), 114, np.uint8)
        canvas[top : top + resized_height, left : left + resized_width] = resized
        blob = cv2.dnn.blobFromImage(
            canvas, 1 / 255, (self.input_size_px,) * 2, swapRB=True, crop=False
        )
        self.net.setInput(blob)
        output = np.asarray(self.net.forward())
        if output.ndim != 3 or output.shape[0] != 1:
            raise ValueError("unsupported model output shape")
        expected = 4 + len(self.class_names)
        rows = output[0].T if output.shape[1] == expected else output[0]
        if rows.ndim != 2 or rows.shape[1] != expected:
            raise ValueError("model output does not match class metadata")
        proposals: list[Detection] = []
        for row in rows:
            score = float(row[4 + self.balloon_index])
            if not np.isfinite(score) or score < config.score_threshold:
                continue
            center_x, center_y, box_width, box_height = map(float, row[:4])
            if (
                not all(np.isfinite(value) for value in (center_x, center_y, box_width, box_height))
                or box_width <= 0
                or box_height <= 0
            ):
                continue
            x1 = max(float(roi_x), (center_x - box_width / 2 - left) / scale + roi_x)
            y1 = max(float(roi_y), (center_y - box_height / 2 - top) / scale + roi_y)
            x2 = min(float(roi_x + roi_width), (center_x + box_width / 2 - left) / scale + roi_x)
            y2 = min(float(roi_y + roi_height), (center_y + box_height / 2 - top) / scale + roi_y)
            if x2 - x1 < config.min_visual_size_px or y2 - y1 < config.min_visual_size_px:
                continue
            proposals.append(
                Detection(
                    (x1 + x2) / 2,
                    (y1 + y2) / 2,
                    (x2 - x1) * (y2 - y1),
                    (x1, y1, x2 - x1, y2 - y1),
                    score,
                )
            )
        accepted: list[Detection] = []
        for item in sorted(proposals, key=lambda proposal: proposal.score or 0, reverse=True):
            if all(
                _intersection_over_union(item.box_xywh, chosen.box_xywh) < 0.5
                for chosen in accepted
            ):
                accepted.append(item)
        return accepted


def _intersection_over_union(
    first: tuple[float, float, float, float] | None,
    second: tuple[float, float, float, float] | None,
) -> float:
    if first is None or second is None:
        return 0.0
    ax, ay, aw, ah = first
    bx, by, bw, bh = second
    overlap = max(0.0, min(ax + aw, bx + bw) - max(ax, bx)) * max(
        0.0, min(ay + ah, by + bh) - max(ay, by)
    )
    union = aw * ah + bw * bh - overlap
    return overlap / union if union > 0 else 0.0
