from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DetectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal[1] = 1
    threshold: int = Field(default=72, ge=0, le=255)
    min_area_px: int = Field(default=350, ge=10, le=100000)
    max_area_px: int = Field(default=25000, ge=10, le=307200)
    prediction_ms: int = Field(default=120, ge=0, le=500)
    score_threshold: float = Field(default=0.5, ge=0.01, le=1)
    min_visual_size_px: int = Field(default=12, ge=2, le=1000)
    track_expiry_ms: int = Field(default=500, ge=50, le=5000)
    roi: tuple[float, float, float, float] | None = None

    @model_validator(mode="after")
    def validate_area(self) -> DetectorConfig:
        if self.min_area_px >= self.max_area_px:
            raise ValueError("max_area_px must exceed min_area_px")
        if self.roi is not None:
            x, y, width, height = self.roi
            if (
                min(x, y, width, height) < 0
                or width <= 0
                or height <= 0
                or x + width > 1
                or y + height > 1
            ):
                raise ValueError("roi must be a nonempty normalized rectangle inside the image")
        return self


class SimulationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal[1] = 1
    mode: Literal["simulation"] = "simulation"
    seed: int = Field(default=7, ge=0, le=2**31 - 1)
    width_px: int = Field(default=640, ge=320, le=1920)
    height_px: int = Field(default=480, ge=240, le=1080)
    frame_rate_hz: float = Field(default=15, gt=0, le=30)
    data_dir: Path = Path("data")


def load_simulation_settings(path: Path) -> SimulationSettings:
    return SimulationSettings.model_validate(json.loads(path.read_text(encoding="utf-8")))


class ObservationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal[1] = 1
    mode: Literal["camera"] = "camera"
    camera_device: str | int = "auto"
    width_px: int = Field(default=640, ge=160, le=3840)
    height_px: int = Field(default=480, ge=120, le=2160)
    frame_rate_hz: float = Field(default=15, gt=0, le=60)
    camera_properties: dict[str, float] = Field(default_factory=dict)
    camera_reopen_s: float = Field(default=1, ge=0.1, le=30)
    freshness_ms: int = Field(default=1000, ge=100, le=10000)
    red_contour_demo: bool = False
    model_path: Path | None = None
    model_metadata_path: Path | None = None
    data_dir: Path = Path("data")

    @model_validator(mode="after")
    def validate_model_paths(self) -> ObservationSettings:
        if (self.model_path is None) != (self.model_metadata_path is None):
            raise ValueError("model_path and model_metadata_path must be set together")
        if self.red_contour_demo and self.model_path is not None:
            raise ValueError("red_contour_demo requires model paths to be unset")
        if isinstance(self.camera_device, str) and not self.camera_device.strip():
            raise ValueError("camera_device must be a device path, index, or auto")
        allowed = {
            "exposure",
            "auto_exposure",
            "brightness",
            "contrast",
            "saturation",
            "gain",
            "focus",
            "autofocus",
        }
        if any(key not in allowed for key in self.camera_properties):
            raise ValueError(f"camera_properties keys must be within {sorted(allowed)}")
        if any(not -10000 <= value <= 10000 for value in self.camera_properties.values()):
            raise ValueError("camera property values must be within -10000 and 10000")
        return self


def load_observation_settings(path: Path) -> ObservationSettings:
    return ObservationSettings.model_validate(json.loads(path.read_text(encoding="utf-8")))
