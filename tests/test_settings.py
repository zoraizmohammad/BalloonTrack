from pathlib import Path

import pytest
from pydantic import ValidationError

from balloontrack.config import SimulationSettings, load_simulation_settings


def test_repository_simulation_config_is_valid() -> None:
    settings = load_simulation_settings(Path(__file__).parents[1] / "config" / "simulation.json")
    assert settings.mode == "simulation"
    assert settings.frame_rate_hz == 15
    with pytest.raises(ValidationError):
        SimulationSettings(frame_rate_hz=0)
    with pytest.raises(ValidationError):
        SimulationSettings.model_validate({"mode": "hardware", "seed": 7})
