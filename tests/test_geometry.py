from datetime import date

import numpy as np
import pytest

from balloontrack.calibration import CalibrationProfile
from balloontrack.geometry import associate_surface


def validated_synthetic_profile() -> CalibrationProfile:
    camera = {
        "width_px": 100,
        "height_px": 100,
        "focal_x_px": 80,
        "focal_y_px": 80,
        "center_x_px": 50,
        "center_y_px": 50,
        "distortion": [0, 0, 0, 0],
    }
    identity = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    return CalibrationProfile.model_validate(
        {
            "profile_id": "synthetic-only",
            "color": {**camera, "device_id": "color"},
            "depth": {**camera, "device_id": "depth"},
            "depth_quantity": "axial_depth_m",
            "depth_to_color": {
                "from_frame": "depth",
                "to_frame": "color",
                "rotation_row_major": identity,
                "translation_m": [0, 0, 0],
            },
            "color_to_platform": {
                "from_frame": "color",
                "to_frame": "platform",
                "rotation_row_major": identity,
                "translation_m": [0, 0, 0],
            },
            "evidence": {
                "reviewer": "synthetic test",
                "reviewed_on": str(date.today()),
                "method": "known exact synthetic transform",
                "heldout_locations": 1,
                "residual_rms_m": 0,
                "notes": "Synthetic geometry only; not a hardware result",
            },
        }
    )


def test_surface_association_and_rejections() -> None:
    profile = validated_synthetic_profile()
    depth = np.full((100, 100), np.nan, dtype=np.float32)
    depth[40:60, 40:60] = 1
    valid = np.isfinite(depth)
    args = (
        profile,
        "color",
        "depth",
        (100, 100),
        depth,
        valid,
        (39, 39, 22, 22),
        1_000_000_000,
        1_010_000_000,
        30,
        20,
        0.05,
    )
    result = associate_surface(*args)
    assert result is not None
    assert result.median_axial_depth_m == pytest.approx(1)
    assert result.valid_support >= 20
    assert associate_surface(*args[:8], 1_100_000_000, *args[9:]) is None
    mixed = depth.copy()
    mixed[40:50, 40:60] = 1.3
    assert (
        associate_surface(
            profile,
            "color",
            "depth",
            (100, 100),
            mixed,
            valid,
            (39, 39, 22, 22),
            1,
            1,
            30,
            20,
            0.05,
        )
        is None
    )
    with pytest.raises(ValueError, match="profile"):
        associate_surface(
            profile,
            "other",
            "depth",
            (100, 100),
            depth,
            valid,
            (39, 39, 22, 22),
            1,
            1,
            30,
            20,
            0.05,
        )
