from __future__ import annotations

import argparse
from pathlib import Path
import threading

import uvicorn

from balloontrack.api import create_app
from balloontrack.config import load_observation_settings, load_simulation_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="BalloonTrack host")
    parser.add_argument(
        "mode", nargs="?", choices=("demo", "replay", "camera", "hardware"), default="demo"
    )
    parser.add_argument("session_id", nargs="?")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--console", action="store_true", help="print camera visual status")
    args = parser.parse_args()
    if args.console and args.mode != "camera":
        parser.error("--console is available only in camera mode")
    if args.host not in ("127.0.0.1", "localhost"):
        parser.error(
            "LAN binding requires an authenticated deployment profile, which is not implemented"
        )
    if args.mode == "replay" and not args.session_id:
        parser.error("replay requires a session ID")
    mode = "simulation" if args.mode == "demo" else args.mode
    if mode == "simulation":
        from balloontrack.runtime import Runtime

        settings = load_simulation_settings(args.config or Path("config/simulation.json"))
        runtime = Runtime(
            mode=mode,
            data_dir=args.data_dir or settings.data_dir,
            seed=settings.seed,
            width_px=settings.width_px,
            height_px=settings.height_px,
            frame_rate_hz=settings.frame_rate_hz,
        )
        app = create_app(runtime)
    elif mode == "camera":
        from balloontrack.observation import ObservationRuntime

        camera_settings = load_observation_settings(
            args.config or Path("config/camera.example.json")
        )
        if args.data_dir is not None:
            camera_settings = camera_settings.model_copy(update={"data_dir": args.data_dir})
        camera_runtime = ObservationRuntime(camera_settings)
        app = create_app(camera_runtime)
    else:
        from balloontrack.runtime import Runtime

        runtime = Runtime(
            mode=mode, data_dir=args.data_dir or Path("data"), replay_id=args.session_id
        )
        app = create_app(runtime)
    console_stop = threading.Event()
    console_thread = None
    if args.console:
        from balloontrack.camera_console import watch_camera_status

        console_thread = threading.Thread(
            target=watch_camera_status,
            args=(camera_runtime, console_stop),
            name="balloontrack-camera-console",
            daemon=True,
        )
        console_thread.start()
    try:
        uvicorn.run(app, host=args.host, port=args.port, reload=False, workers=1)
    finally:
        console_stop.set()
        if console_thread is not None:
            console_thread.join(timeout=2)


if __name__ == "__main__":
    main()
