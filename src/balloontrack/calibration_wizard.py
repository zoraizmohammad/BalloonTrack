from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from balloontrack.calibration import CalibrationProfile, CameraIntrinsics


@dataclass(frozen=True)
class CameraCalibrationResult:
    draft_profile: CalibrationProfile
    reprojection_rms_px: float
    accepted_images: int
    rejected_images: int


def calibrate_color_camera(
    paths: list[Path],
    device_id: str,
    profile_id: str,
    inner_corners: tuple[int, int],
    square_size_m: float,
) -> CameraCalibrationResult:
    if len(paths) < 3 or min(inner_corners) < 3 or square_size_m <= 0:
        raise ValueError(
            "at least three images, a valid checkerboard and positive square size are required"
        )
    cols, rows = inner_corners
    object_grid = np.zeros((cols * rows, 3), np.float32)
    object_grid[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square_size_m
    object_points: list[np.ndarray] = []
    image_points: list[np.ndarray] = []
    image_size: tuple[int, int] | None = None
    rejected = 0
    for path in paths:
        gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            rejected += 1
            continue
        size = (gray.shape[1], gray.shape[0])
        if image_size is None:
            image_size = size
        if size != image_size:
            raise ValueError("calibration images must share one resolution")
        found, corners = cv2.findChessboardCorners(gray, inner_corners)
        if not found:
            rejected += 1
            continue
        refined = cv2.cornerSubPix(
            gray,
            corners,
            (11, 11),
            (-1, -1),
            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001),
        )
        object_points.append(object_grid)
        image_points.append(refined)
    if len(object_points) < 3 or image_size is None:
        raise ValueError("fewer than three usable checkerboard views")
    rms, matrix, distortion, _, _ = cv2.calibrateCamera(
        object_points,
        image_points,
        image_size,
        np.eye(3, dtype=np.float64),
        np.zeros(5, dtype=np.float64),
    )
    if not np.isfinite(matrix).all() or not np.isfinite(distortion).all() or not np.isfinite(rms):
        raise ValueError("calibration returned non-finite values")
    intrinsics = CameraIntrinsics(
        device_id=device_id,
        width_px=image_size[0],
        height_px=image_size[1],
        focal_x_px=float(matrix[0, 0]),
        focal_y_px=float(matrix[1, 1]),
        center_x_px=float(matrix[0, 2]),
        center_y_px=float(matrix[1, 2]),
        distortion=[float(value) for value in distortion.ravel()],
    )
    return CameraCalibrationResult(
        CalibrationProfile(profile_id=profile_id, color=intrinsics),
        float(rms),
        len(object_points),
        rejected,
    )
