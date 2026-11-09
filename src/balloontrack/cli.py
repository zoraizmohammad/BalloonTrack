from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from balloontrack.api import create_app
from balloontrack.config import load_simulation_settings
from balloontrack.runtime import Runtime


def main() -> None:
    parser = argparse.ArgumentParser(description="BalloonTrack host")
    parser.add_argument("mode", nargs="?", choices=("demo", "replay", "hardware"), default="demo")
    parser.add_argument("session_id", nargs="?")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--config", type=Path, default=Path("config/simulation.json"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"):
        parser.error(
            "LAN binding requires an authenticated deployment profile, which is not implemented"
        )
    if args.mode == "replay" and not args.session_id:
        parser.error("replay requires a session ID")
    mode = "simulation" if args.mode == "demo" else args.mode
    if mode == "simulation":
        settings = load_simulation_settings(args.config)
        runtime = Runtime(
            mode=mode,
            data_dir=args.data_dir or settings.data_dir,
            seed=settings.seed,
            width_px=settings.width_px,
            height_px=settings.height_px,
            frame_rate_hz=settings.frame_rate_hz,
        )
    else:
        runtime = Runtime(
            mode=mode, data_dir=args.data_dir or Path("data"), replay_id=args.session_id
        )
    uvicorn.run(create_app(runtime), host=args.host, port=args.port, reload=False, workers=1)


if __name__ == "__main__":
    main()
