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

    @model_validator(mode="after")
    def validate_area(self) -> DetectorConfig:
        if self.min_area_px >= self.max_area_px:
            raise ValueError("max_area_px must exceed min_area_px")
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
