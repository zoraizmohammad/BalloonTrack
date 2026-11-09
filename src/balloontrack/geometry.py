from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from balloontrack.calibration import CalibrationProfile


@dataclass(frozen=True)
class SurfaceObservation:
    position_color_m: tuple[float, float, float]
    valid_support: int
    median_axial_depth_m: float
    receipt_skew_ms: float
    provenance: str = "projected valid depth returns on visible surface"


def associate_surface(
    profile: CalibrationProfile,
    color_device_id: str,
    depth_device_id: str,
    color_size: tuple[int, int],
    depth_m: np.ndarray,
    valid: np.ndarray,
    color_roi_xywh: tuple[float, float, float, float],
    color_receipt_ns: int,
    depth_receipt_ns: int,
    max_receipt_skew_ms: float,
    minimum_support: int,
    maximum_depth_spread_m: float,
) -> SurfaceObservation | None:
    depth_size = (depth_m.shape[1], depth_m.shape[0]) if depth_m.ndim == 2 else (0, 0)
    if not profile.metric_association_ready(
        color_device_id, depth_device_id, color_size, depth_size
    ):
        raise ValueError("profile is not validated for these devices and resolutions")
    if (
        valid.shape != depth_m.shape
        or max_receipt_skew_ms <= 0
        or minimum_support < 1
        or maximum_depth_spread_m <= 0
    ):
        raise ValueError("invalid depth shape or association bounds")
    skew_ms = abs(color_receipt_ns - depth_receipt_ns) / 1e6
    if skew_ms > max_receipt_skew_ms:
        return None
    depth_intrinsics = profile.depth
    transform = profile.depth_to_color
    color_intrinsics = profile.color
    assert depth_intrinsics is not None and transform is not None
    good = valid.astype(bool) & np.isfinite(depth_m) & (depth_m > 0)
    yy, xx = np.nonzero(good)
    if xx.size < minimum_support:
        return None
    pixels = np.column_stack((xx, yy)).astype(np.float64).reshape(-1, 1, 2)
    depth_matrix = np.array(
        [
            [depth_intrinsics.focal_x_px, 0, depth_intrinsics.center_x_px],
            [0, depth_intrinsics.focal_y_px, depth_intrinsics.center_y_px],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )
    rays = cv2.undistortPoints(
        pixels, depth_matrix, np.asarray(depth_intrinsics.distortion, dtype=np.float64)
    ).reshape(-1, 2)
    z = depth_m[good].astype(np.float64)
    depth_points = np.column_stack((rays[:, 0] * z, rays[:, 1] * z, z))
    rotation = np.asarray(transform.rotation_row_major, dtype=np.float64).reshape(3, 3)
    color_points = depth_points @ rotation.T + np.asarray(transform.translation_m)
    front = color_points[:, 2] > 0
    color_points = color_points[front]
    if color_points.shape[0] < minimum_support:
        return None
    color_matrix = np.array(
        [
            [color_intrinsics.focal_x_px, 0, color_intrinsics.center_x_px],
            [0, color_intrinsics.focal_y_px, color_intrinsics.center_y_px],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )
    projected, _ = cv2.projectPoints(
        color_points,
        np.zeros(3),
        np.zeros(3),
        color_matrix,
        np.asarray(color_intrinsics.distortion, dtype=np.float64),
    )
    projected = projected.reshape(-1, 2)
    x, y, width, height = color_roi_xywh
    if width <= 0 or height <= 0:
        raise ValueError("ROI must have positive size")
    margin = min(width, height) * 0.2
    interior = (
        (projected[:, 0] >= x + margin)
        & (projected[:, 0] <= x + width - margin)
        & (projected[:, 1] >= y + margin)
        & (projected[:, 1] <= y + height - margin)
    )
    support = color_points[interior]
    if support.shape[0] < minimum_support:
        return None
    spread = float(np.percentile(support[:, 2], 90) - np.percentile(support[:, 2], 10))
    if spread > maximum_depth_spread_m:
        return None
    center = np.median(support, axis=0)
    return SurfaceObservation(
        (float(center[0]), float(center[1]), float(center[2])),
        len(support),
        float(center[2]),
        skew_ms,
    )
