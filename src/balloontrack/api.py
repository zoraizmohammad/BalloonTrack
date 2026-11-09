from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from balloontrack.config import DetectorConfig
from balloontrack.runtime import Runtime


def create_app(runtime: Runtime | None = None) -> FastAPI:
    owned_runtime = runtime or Runtime()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        owned_runtime.start()
        yield
        owned_runtime.close()

    app = FastAPI(title="BalloonTrack", version="0.1.0", lifespan=lifespan)
    app.state.runtime = owned_runtime

    @app.get("/api/status")
    def status() -> dict:
        return owned_runtime.status()

    @app.get("/api/config", response_model=DetectorConfig)
    def get_config() -> DetectorConfig:
        return owned_runtime.config

    @app.put("/api/config", response_model=DetectorConfig)
    def put_config(config: DetectorConfig) -> DetectorConfig:
        return owned_runtime.update_config(config)

    @app.post("/api/control/stop")
    def stop() -> dict:
        return owned_runtime.stop()

    @app.get("/api/sessions")
    def sessions() -> list[dict]:
        return owned_runtime.store.list_sessions()

    @app.post("/api/sessions/start")
    def start_session() -> dict:
        try:
            return owned_runtime.store.start(owned_runtime.mode)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/api/sessions/stop")
    def stop_session() -> dict:
        try:
            return owned_runtime.store.stop()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.get("/api/preview/{kind}")
    def preview(kind: str) -> StreamingResponse:
        if kind not in ("color", "depth"):
            raise HTTPException(status_code=404, detail="unknown preview")

        def frames():
            last_frame = None
            while not owned_runtime.shutdown.is_set():
                jpeg = owned_runtime.preview(kind)
                if jpeg is not None and jpeg is not last_frame:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                    last_frame = jpeg
                time.sleep(0.08)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    built_dashboard = Path(__file__).resolve().parents[2] / "dashboard" / "dist"
    if built_dashboard.is_dir():
        app.mount("/assets", StaticFiles(directory=built_dashboard / "assets"), name="assets")

        @app.get("/{path:path}")
        def dashboard(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(status_code=404)
            return FileResponse(built_dashboard / "index.html")

    return app
