from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DetectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    threshold: int = Field(default=72, ge=0, le=255)
    min_area_px: int = Field(default=350, ge=10, le=100000)
    max_area_px: int = Field(default=25000, ge=10, le=307200)
    prediction_ms: int = Field(default=120, ge=0, le=500)

    @model_validator(mode="after")
    def validate_area(self) -> DetectorConfig:
        if self.min_area_px >= self.max_area_px:
            raise ValueError("max_area_px must exceed min_area_px")
        return self
