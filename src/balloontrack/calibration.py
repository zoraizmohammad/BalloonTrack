from __future__ import annotations

from datetime import date
import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator


class CameraIntrinsics(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    device_id: str = Field(min_length=1)
    width_px: int = Field(gt=0, le=10000)
    height_px: int = Field(gt=0, le=10000)
    focal_x_px: float = Field(gt=0)
    focal_y_px: float = Field(gt=0)
    center_x_px: float
    center_y_px: float
    distortion: list[float] = Field(min_length=4, max_length=14)


class RigidTransform(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    from_frame: str = Field(min_length=1)
    to_frame: str = Field(min_length=1)
    rotation_row_major: list[float] = Field(min_length=9, max_length=9)
    translation_m: list[float] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def valid_rotation(self) -> RigidTransform:
        rotation = np.asarray(self.rotation_row_major).reshape(3, 3)
        if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-3) or not math.isclose(
            float(np.linalg.det(rotation)), 1.0, abs_tol=1e-3
        ):
            raise ValueError("rotation must be a proper orthonormal matrix")
        if self.from_frame == self.to_frame:
            raise ValueError("transform frames must differ")
        return self


class ValidationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    reviewer: str = Field(min_length=1)
    reviewed_on: date
    method: str = Field(min_length=10)
    heldout_locations: int = Field(ge=1)
    residual_rms_m: float = Field(ge=0)
    notes: str = Field(min_length=10)


class CalibrationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: int = Field(default=1, ge=1, le=1)
    profile_id: str = Field(min_length=1)
    color: CameraIntrinsics
    depth: CameraIntrinsics | None = None
    depth_quantity: Literal["axial_depth_m"] | None = None
    depth_to_color: RigidTransform | None = None
    color_to_platform: RigidTransform | None = None
    evidence: ValidationEvidence | None = None

    @model_validator(mode="after")
    def compatible_frames(self) -> CalibrationProfile:
        if self.depth_to_color and (
            self.depth is None
            or self.depth_to_color.from_frame != self.depth.device_id
            or self.depth_to_color.to_frame != self.color.device_id
        ):
            raise ValueError("depth-to-color frames must match device IDs")
        if self.color_to_platform and self.color_to_platform.from_frame != self.color.device_id:
            raise ValueError("color-to-platform source must match color device")
        return self

    def metric_association_ready(
        self,
        color_device_id: str,
        depth_device_id: str,
        color_size: tuple[int, int],
        depth_size: tuple[int, int],
    ) -> bool:
        return bool(
            self.depth
            and self.depth_quantity == "axial_depth_m"
            and self.depth_to_color
            and self.color_to_platform
            and self.evidence
            and self.color.device_id == color_device_id
            and self.depth.device_id == depth_device_id
            and (self.color.width_px, self.color.height_px) == color_size
            and (self.depth.width_px, self.depth.height_px) == depth_size
        )


def project_depth_point(
    x_px: float, y_px: float, axial_depth_m: float, intrinsics: CameraIntrinsics
) -> np.ndarray:
    if not math.isfinite(axial_depth_m) or axial_depth_m <= 0:
        raise ValueError("axial depth must be positive and finite")
    return np.array(
        [
            (x_px - intrinsics.center_x_px) * axial_depth_m / intrinsics.focal_x_px,
            (y_px - intrinsics.center_y_px) * axial_depth_m / intrinsics.focal_y_px,
            axial_depth_m,
        ]
    )


def transform_point(point_m: np.ndarray, transform: RigidTransform) -> np.ndarray:
    if point_m.shape != (3,) or not np.isfinite(point_m).all():
        raise ValueError("point must be a finite 3D vector")
    rotation = np.asarray(transform.rotation_row_major).reshape(3, 3)
    return rotation @ point_m + np.asarray(transform.translation_m)
