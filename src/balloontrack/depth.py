from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class DepthQuality:
    valid_fraction: float
    median_range_m: float | None
    sample_count: int
    clock_domain: str = "host_monotonic_receipt"


def independent_depth_quality(depth_m: np.ndarray, valid: np.ndarray) -> DepthQuality:
    if depth_m.shape != valid.shape or depth_m.ndim != 2:
        raise ValueError("depth and validity mask dimensions must match")
    good = valid.astype(bool) & np.isfinite(depth_m) & (depth_m > 0)
    samples = depth_m[good]
    return DepthQuality(
        float(samples.size / depth_m.size),
        float(np.median(samples)) if samples.size else None,
        int(samples.size),
    )


class SEN0581DepthSource:
    def __init__(self) -> None:
        raise RuntimeError(
            "SEN0581 decoding is blocked: metadata fields, units and real captures are unverified"
        )
