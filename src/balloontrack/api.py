from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from balloontrack.config import DetectorConfig
from balloontrack.calibration import CalibrationProfile
from balloontrack.evaluation import summarize_labeled_frames
from balloontrack.runtime import Runtime


class FrameLabel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    session_id: str
    frame_id: int = Field(ge=0)
    visible: bool
    box: tuple[float, float, float, float] | None = None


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
            return owned_runtime.finish_recording()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.get("/api/sessions/{session_id}/export.csv")
    def export_session_csv(session_id: str) -> Response:
        try:
            content = owned_runtime.store.export_csv(session_id)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        return Response(
            content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={session_id}.csv"},
        )

    @app.get("/api/datasets/frames")
    def dataset_frames(session_id: str) -> list[dict]:
        try:
            return owned_runtime.store.list_frames(session_id)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/api/datasets/frame/{session_id}/{frame_id}/color")
    def dataset_color(session_id: str, frame_id: int) -> FileResponse:
        try:
            return FileResponse(
                owned_runtime.store.color_path(session_id, frame_id), media_type="image/jpeg"
            )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @app.put("/api/datasets/labels")
    def dataset_label(label: FrameLabel) -> dict:
        try:
            return owned_runtime.store.set_label(
                label.session_id, label.frame_id, label.visible, label.box
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.get("/api/experiments/summary")
    def experiment_summary(session_id: str) -> dict:
        try:
            return summarize_labeled_frames(owned_runtime.store.list_frames(session_id))
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/api/calibration/profiles")
    def calibration_profiles() -> list[dict]:
        return owned_runtime.calibrations.list_profiles()

    @app.get("/api/calibration/active")
    def active_calibration() -> dict | None:
        profile = owned_runtime.calibrations.active()
        return profile.model_dump(mode="json") if profile else None

    @app.post("/api/calibration/profiles")
    def import_calibration(profile: CalibrationProfile) -> dict:
        try:
            return owned_runtime.calibrations.import_profile(profile)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/api/calibration/activate/{profile_id}")
    def activate_calibration(profile_id: str) -> dict:
        try:
            profile = owned_runtime.calibrations.activate(profile_id)
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        owned_runtime.stop()
        return profile.model_dump(mode="json")

    @app.post("/api/calibration/rollback")
    def rollback_calibration() -> dict:
        try:
            profile = owned_runtime.calibrations.rollback()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        owned_runtime.stop()
        return profile.model_dump(mode="json")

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
