from pathlib import Path

import cv2
import numpy as np
import pytest

from balloontrack.calibration_wizard import calibrate_color_camera


def checkerboard() -> np.ndarray:
    image = np.full((320, 360), 255, np.uint8)
    for row in range(7):
        for col in range(8):
            if (row + col) % 2 == 0:
                cv2.rectangle(
                    image,
                    (20 + 40 * col, 20 + 40 * row),
                    (20 + 40 * (col + 1), 20 + 40 * (row + 1)),
                    0,
                    -1,
                )
    return image


def test_camera_wizard_creates_draft_from_synthetic_views(tmp_path: Path) -> None:
    base = checkerboard()
    paths = []
    for index, shift in enumerate((0, 4, -4)):
        affine = np.float32([[1, 0.01 * index, shift], [0.01 * index, 1, shift]])
        image = cv2.warpAffine(base, affine, (360, 320), borderValue=255)
        path = tmp_path / f"view-{index}.png"
        cv2.imwrite(str(path), image)
        paths.append(path)
    result = calibrate_color_camera(paths, "synthetic-camera", "draft", (7, 6), 0.02)
    assert result.accepted_images == 3
    assert result.draft_profile.color.width_px == 360
    assert result.draft_profile.evidence is None
    assert not result.draft_profile.metric_association_ready(
        "synthetic-camera", "depth", (360, 320), (100, 100)
    )
    with pytest.raises(ValueError, match="three"):
        calibrate_color_camera(paths[:2], "synthetic-camera", "bad", (7, 6), 0.02)
