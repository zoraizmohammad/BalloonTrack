from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import time
from typing import TYPE_CHECKING, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from balloontrack.config import DetectorConfig
from balloontrack.calibration import CalibrationProfile
from balloontrack.evaluation import summarize_labeled_frames
from balloontrack.experiments import compare_image_space_baselines

if TYPE_CHECKING:
    from balloontrack.runtime import Runtime
    from balloontrack.observation import ObservationRuntime


class FrameLabel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    session_id: str
    frame_id: int = Field(ge=0)
    visible: bool
    box: tuple[float, float, float, float] | None = None


class ReplayCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    action: Literal["play", "pause", "seek", "speed"]
    frame_index: int | None = Field(default=None, ge=0)
    speed: float | None = Field(default=None, ge=0.25, le=2)


class SimulatedButtonCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pressed: bool


def create_app(runtime: Runtime | ObservationRuntime | None = None) -> FastAPI:
    if runtime is None:
        from balloontrack.runtime import Runtime

        runtime = Runtime()
    owned_runtime = runtime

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

    @app.get("/api/replay/status")
    def replay_status() -> dict:
        try:
            return owned_runtime.replay_status()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/api/replay/control")
    def replay_control(command: ReplayCommand) -> dict:
        try:
            return owned_runtime.control_replay(command.action, command.frame_index, command.speed)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.get("/api/config", response_model=DetectorConfig)
    def get_config() -> DetectorConfig:
        return owned_runtime.config

    @app.put("/api/config", response_model=DetectorConfig)
    def put_config(config: DetectorConfig) -> DetectorConfig:
        return owned_runtime.update_config(config)

    @app.get("/api/config/history")
    def config_history() -> list[dict]:
        return owned_runtime.config_store.history()

    @app.post("/api/config/rollback", response_model=DetectorConfig)
    def rollback_config() -> DetectorConfig:
        try:
            return owned_runtime.rollback_config()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/api/control/stop")
    def stop() -> dict:
        return owned_runtime.stop()

    @app.post("/api/simulation/button")
    def simulated_button(command: SimulatedButtonCommand) -> dict:
        try:
            return owned_runtime.simulated_button(command.pressed)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/api/simulation/track")
    def simulated_track() -> dict:
        try:
            return owned_runtime.simulated_track()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.get("/api/sessions")
    def sessions() -> list[dict]:
        return owned_runtime.store.list_sessions()

    @app.post("/api/sessions/start")
    def start_session(clip_type: Literal["balloon_motion", "empty_scene"] | None = None) -> dict:
        try:
            if clip_type is not None:
                from balloontrack.observation import ObservationRuntime

                if not isinstance(owned_runtime, ObservationRuntime):
                    raise ValueError("typed clips require camera mode")
                if owned_runtime.status()["visual_state"] in ("NO_CAMERA", "STALE"):
                    raise ValueError("wait for a live camera preview before recording")
                return owned_runtime.start_recording(clip_type=clip_type)
            return owned_runtime.start_recording()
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

    @app.get("/api/sessions/{session_id}/timeline")
    def session_timeline(session_id: str) -> dict:
        try:
            return owned_runtime.store.timeline(session_id)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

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

    @app.get("/api/experiments/compare")
    def compare_experiment(session_id: str) -> dict:
        try:
            return compare_image_space_baselines(
                owned_runtime.store, session_id, owned_runtime.config
            )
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
        if owned_runtime.mode == "camera" and kind == "depth":
            raise HTTPException(status_code=404, detail="depth is unavailable in camera mode")

        def frames():
            last_frame = None
            while not owned_runtime.shutdown.is_set():
                jpeg = owned_runtime.preview(kind)
                if jpeg is not None and jpeg is not last_frame:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                    last_frame = jpeg
                time.sleep(0.08)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    dashboard_root = Path(__file__).resolve().parents[2] / "dashboard"

    @app.get("/recordings", include_in_schema=False)
    def camera_recordings() -> FileResponse:
        if owned_runtime.mode != "camera":
            raise HTTPException(status_code=404, detail="camera mode required")
        return FileResponse(
            dashboard_root / "recordings.html", headers={"Cache-Control": "no-store"}
        )

    @app.get("/console", include_in_schema=False)
    def simulation_console() -> FileResponse:
        console_page = dashboard_root.parent / "turret" / "static" / "index.html"
        if owned_runtime.mode != "simulation" or not console_page.is_file():
            raise HTTPException(status_code=404, detail="simulation console unavailable")
        return FileResponse(console_page, headers={"Cache-Control": "no-store"})

    built_dashboard = dashboard_root / "dist"
    if built_dashboard.is_dir():
        app.mount("/assets", StaticFiles(directory=built_dashboard / "assets"), name="assets")

        @app.get("/{path:path}")
        def dashboard(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(status_code=404)
            return FileResponse(built_dashboard / "index.html")

    return app
