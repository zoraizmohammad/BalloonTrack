from __future__ import annotations

import argparse
import json
from pathlib import Path

from balloontrack.calibration_wizard import calibrate_color_camera


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a draft UVC intrinsics profile from checkerboard images"
    )
    parser.add_argument("image_dir", type=Path)
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--profile-id", required=True)
    parser.add_argument("--corners", nargs=2, type=int, metavar=("COLUMNS", "ROWS"), required=True)
    parser.add_argument("--square-m", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = sorted(
        path
        for path in args.image_dir.iterdir()
        if path.suffix.lower() in (".png", ".jpg", ".jpeg")
    )
    result = calibrate_color_camera(
        paths, args.device_id, args.profile_id, tuple(args.corners), args.square_m
    )
    args.output.write_text(result.draft_profile.model_dump_json(indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "reprojection_rms_px": result.reprojection_rms_px,
                "accepted_images": result.accepted_images,
                "rejected_images": result.rejected_images,
                "draft_only": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
