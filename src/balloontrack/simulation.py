from __future__ import annotations

from dataclasses import dataclass
import math

import cv2
import numpy as np


@dataclass(frozen=True)
class SimulatedFrame:
    color_bgr: np.ndarray
    depth_m: np.ndarray
    depth_valid: np.ndarray
    frame_id: int
    time_s: float
    true_center_px: tuple[float, float]


class SimulatedScene:
    def __init__(self, seed: int = 7, width: int = 640, height: int = 480) -> None:
        self.seed = seed
        self.width = width
        self.height = height

    def frame(self, frame_id: int, time_s: float) -> SimulatedFrame:
        rng = np.random.default_rng(self.seed + frame_id)
        x = self.width * (0.5 + 0.27 * math.sin(0.68 * time_s))
        y = self.height * (0.48 + 0.18 * math.sin(0.91 * time_s + 0.5))
        background = int(185 + 13 * math.sin(time_s * 0.13))
        color: np.ndarray = np.full((self.height, self.width, 3), background, dtype=np.uint8)
        noise = rng.normal(0, 4, (self.height, self.width, 1))
        color = np.clip(color.astype(np.float32) + noise, 0, 255).astype(np.uint8)
        cv2.ellipse(color, (int(x), int(y)), (37, 44), 0, 0, 360, (24, 26, 31), -1)
        cv2.circle(color, (95, 100), 9, (42, 44, 48), -1)
        if frame_id % 90 in range(58, 65):
            cv2.rectangle(
                color, (int(x) - 45, int(y) - 8), (int(x) + 45, int(y) + 8), (170, 170, 170), -1
            )

        depth = np.full((100, 100), 1.15, dtype=np.float32)
        depth += rng.normal(0, 0.008, depth.shape).astype(np.float32)
        yy, xx = np.ogrid[:100, :100]
        sensor_x = 50 + 24 * math.sin(0.68 * time_s + 0.2)
        sensor_y = 48 + 16 * math.sin(0.91 * time_s + 0.7)
        synthetic_surface = ((xx - sensor_x) / 7) ** 2 + ((yy - sensor_y) / 9) ** 2 < 1
        depth[synthetic_surface] = 0.83 + rng.normal(0, 0.006, synthetic_surface.sum())
        valid = rng.random(depth.shape) > 0.07
        if frame_id % 80 in range(65, 73):
            valid[:] = False
        depth[~valid] = np.nan
        return SimulatedFrame(color, depth, valid, frame_id, time_s, (x, y))


def depth_preview(depth_m: np.ndarray, valid: np.ndarray) -> np.ndarray:
    normalized = np.clip((depth_m - 0.15) / 1.35, 0, 1)
    gray = np.nan_to_num(255 * (1 - normalized), nan=0).astype(np.uint8)
    image = cv2.applyColorMap(gray, cv2.COLORMAP_TURBO)
    image[~valid] = (36, 37, 42)
    return cv2.resize(image, (400, 400), interpolation=cv2.INTER_NEAREST)
