"""BalloonTrack turret console.

Owns the FEETECH STS servo bus (yaw + pitch) and the fire GPIO, and borrows the
live video and red-balloon track from the camera service on :8000.

Safety invariants:
- Torque starts OFF. Enabling torque first copies the present position into the
  goal so the servo does not jump.
- Every goal is clamped to that axis's [min, max] counts. Until limits are saved,
  each axis gets a provisional window of +/-PROVISIONAL_SPAN around where it was
  first seen.
- Tracking only moves toward a fresh, TRACKING-state target. It holds when the
  target is lost and turns itself off if the page stops polling.
- Firing is manual only: it needs an armed page, a click, and a cooldown. The
  arm expires automatically. E-stop drops torque, tracking and arm.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import serial
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

log = logging.getLogger("turret")
HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "turret.json"

COUNTS_PER_REV = 4096
PROVISIONAL_SPAN = 200  # counts (~17.6 deg) each side until real limits are saved
TARGET_STALE_S = 0.35
PAGE_TIMEOUT_S = 2.0
ARM_TIMEOUT_S = 60.0

DEFAULT_CONFIG: dict[str, Any] = {
    "serial_port": "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B79029497-if00",
    "baud": 1_000_000,
    "camera_url": "http://127.0.0.1:8000",
    "frame_w": 640,
    "frame_h": 480,
    "servo_speed": 1500,  # steps/s written to goal-speed register on torque-on
    "servo_accel": 50,
    "axes": {
        "yaw": {"id": 2, "min": None, "max": None, "invert": False},
        "pitch": {"id": 1, "min": None, "max": None, "invert": False},
    },
    # Closed loop for a camera mounted on the gun: push the target toward the aim point.
    # source: "predicted" uses the Kalman prediction from the camera service (predicted_x/y_px);
    # "measured" uses the raw detection centre (x_px/y_px).
    "track": {"kp": 0.3, "deadband_px": 10, "max_step": 40, "aim_x_px": 320, "aim_y_px": 240, "source": "predicted"},
    # enabled=False: the pin is never claimed. Set True only once relay polarity is confirmed.
    "fire": {"enabled": False, "gpio": 21, "active_high": True, "pulse_ms": 150, "cooldown_ms": 1500},
}


def load_config() -> dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if CONFIG_PATH.exists():
        saved = json.loads(CONFIG_PATH.read_text())
        for key, value in saved.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                for sub, subval in value.items():
                    if isinstance(subval, dict) and isinstance(cfg[key].get(sub), dict):
                        cfg[key][sub].update(subval)
                    else:
                        cfg[key][sub] = subval
            else:
                cfg[key] = value
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2) + "\n")
    tmp.replace(CONFIG_PATH)


# --------------------------------------------------------------------------- servo bus


class NoReply(Exception):
    pass


class StsBus:
    """Minimal FEETECH SCS/STS half-duplex protocol: FF FF id len instr params chk."""

    PING, READ, WRITE = 1, 2, 3
    REG_TORQUE, REG_ACCEL, REG_GOAL, REG_SPEED, REG_PRESENT = 40, 41, 42, 46, 56

    def __init__(self, port: str, baud: int) -> None:
        self.port, self.baud = port, baud
        self.ser: serial.Serial | None = None

    @property
    def is_open(self) -> bool:
        return self.ser is not None

    def open(self) -> None:
        self.ser = serial.Serial(self.port, self.baud, timeout=0.02)

    def close(self) -> None:
        if self.ser is not None:
            try:
                self.ser.close()
            finally:
                self.ser = None

    def _xfer(self, sid: int, instr: int, params: bytes, reply_params: int) -> tuple[int, bytes]:
        assert self.ser is not None
        body = bytes([sid, len(params) + 2, instr]) + params
        self.ser.reset_input_buffer()
        self.ser.write(b"\xff\xff" + body + bytes([~sum(body) & 0xFF]))
        want = 6 + reply_params
        reply = self.ser.read(want)
        if len(reply) != want or reply[:2] != b"\xff\xff" or reply[2] != sid:
            raise NoReply(f"id {sid}: no reply")
        if (~sum(reply[2:-1]) & 0xFF) != reply[-1]:
            raise NoReply(f"id {sid}: bad checksum")
        return reply[4], reply[5:-1]

    def read(self, sid: int, addr: int, n: int) -> tuple[int, bytes]:
        return self._xfer(sid, self.READ, bytes([addr, n]), n)

    def write(self, sid: int, addr: int, data: bytes) -> int:
        status, _ = self._xfer(sid, self.WRITE, bytes([addr]) + data, 0)
        return status


def _signed15(raw: int) -> int:
    """STS speed/load use bit 15 as sign, not two's complement."""
    return -(raw & 0x7FFF) if raw & 0x8000 else raw


# --------------------------------------------------------------------------- fire output


class FireOutput:
    def __init__(self, gpio: int, active_high: bool, enabled: bool) -> None:
        self.gpio = gpio
        self.device = None
        self.error: str | None = None
        if not enabled:
            self.error = "fire output disabled in turret.json"
            return
        try:
            from gpiozero import DigitalOutputDevice

            self.device = DigitalOutputDevice(gpio, active_high=active_high, initial_value=False)
        except Exception as exc:  # pin busy, no lgpio, not a Pi...
            self.error = f"GPIO{gpio} unavailable: {exc}"
            log.warning(self.error)

    @property
    def available(self) -> bool:
        return self.device is not None

    def pulse(self, ms: int) -> None:
        assert self.device is not None
        self.device.on()
        threading.Timer(ms / 1000, self.device.off).start()

    def off(self) -> None:
        if self.device is not None:
            self.device.off()

    def close(self) -> None:
        if self.device is not None:
            self.device.off()
            self.device.close()


# --------------------------------------------------------------------------- turret


class Turret:
    AXES = ("yaw", "pitch")

    def __init__(self) -> None:
        self.cfg = load_config()
        self.lock = threading.RLock()
        self.bus = StsBus(self.cfg["serial_port"], self.cfg["baud"])
        self.bus_error: str | None = "not opened yet"
        self.axis: dict[str, dict[str, Any]] = {
            name: {
                "online": False, "pos": None, "goal": None, "torque": False, "volt": None,
                "temp": None, "load": None, "speed": None, "status": None, "error": None,
                "provisional": None,  # (min, max) window used until limits are saved
            }
            for name in self.AXES
        }
        self.tracking = False
        self.estopped = False
        self.armed_until = 0.0
        self.last_fire = 0.0
        self.shots = 0
        self.last_page_seen = time.monotonic()
        self.target: dict[str, Any] | None = None
        self.target_at = 0.0
        self.camera_error: str | None = "not polled yet"
        self.fire = FireOutput(self.cfg["fire"]["gpio"], self.cfg["fire"]["active_high"], self.cfg["fire"]["enabled"])
        self._stop = threading.Event()
        self._threads = [
            threading.Thread(target=self._servo_loop, name="servo", daemon=True),
            threading.Thread(target=self._camera_loop, name="camera", daemon=True),
        ]

    def start(self) -> None:
        for t in self._threads:
            t.start()

    def shutdown(self) -> None:
        self._stop.set()
        self.estop()
        for t in self._threads:
            t.join(timeout=1)
        self.fire.close()
        self.bus.close()

    # -- limits -----------------------------------------------------------------

    def limits(self, name: str) -> tuple[int, int] | None:
        ax_cfg = self.cfg["axes"][name]
        if ax_cfg["min"] is not None and ax_cfg["max"] is not None:
            return ax_cfg["min"], ax_cfg["max"]
        return self.axis[name]["provisional"]

    def clamp(self, name: str, counts: float) -> int | None:
        lim = self.limits(name)
        if lim is None:
            return None
        return int(round(min(max(counts, lim[0]), lim[1])))

    # -- servo thread -----------------------------------------------------------

    def _servo_loop(self) -> None:
        next_retry = 0.0
        while not self._stop.is_set():
            with self.lock:
                if not self.bus.is_open and time.monotonic() >= next_retry:
                    try:
                        self.bus.open()
                        self.bus_error = None
                    except (serial.SerialException, OSError) as exc:
                        self.bus_error = str(exc)
                        next_retry = time.monotonic() + 2
                if self.bus.is_open:
                    try:
                        self._poll_axes()
                        self._tracking_step()
                    except (serial.SerialException, OSError) as exc:
                        self.bus_error = f"serial error: {exc}"
                        self.bus.close()
                        for ax in self.axis.values():
                            ax.update(online=False, torque=False)
                        next_retry = time.monotonic() + 2
                if self.tracking and time.monotonic() - self.last_page_seen > PAGE_TIMEOUT_S:
                    log.warning("page stopped polling; tracking off, fire disarmed")
                    self.tracking = False
                    self.armed_until = 0.0
            time.sleep(1 / 30)

    def _poll_axes(self) -> None:
        for name in self.AXES:
            ax = self.axis[name]
            sid = self.cfg["axes"][name]["id"]
            try:
                status, data = self.bus.read(sid, StsBus.REG_PRESENT, 8)
                _, tq = self.bus.read(sid, StsBus.REG_TORQUE, 1)
            except NoReply as exc:
                if ax["online"]:
                    log.warning("%s (ID %s) went offline", name, sid)
                ax.update(online=False, error=str(exc), torque=False)
                continue
            pos = data[0] | data[1] << 8
            if not ax["online"]:
                log.info("%s (ID %s) online at %s", name, sid, pos)
            if ax["provisional"] is None:
                lo = max(0, pos - PROVISIONAL_SPAN)
                hi = min(COUNTS_PER_REV - 1, pos + PROVISIONAL_SPAN)
                ax["provisional"] = (lo, hi)
            ax.update(
                online=True, error=None, status=status, pos=pos, torque=bool(tq[0]),
                speed=_signed15(data[2] | data[3] << 8), load=_signed15(data[4] | data[5] << 8),
                volt=data[6] / 10, temp=data[7],
            )
            if ax["goal"] is None or not ax["torque"]:
                ax["goal"] = pos

    def _write_goal(self, name: str, counts: int) -> None:
        sid = self.cfg["axes"][name]["id"]
        self.bus.write(sid, StsBus.REG_GOAL, int(counts).to_bytes(2, "little"))
        self.axis[name]["goal"] = counts

    def _tracking_step(self) -> None:
        # Take one snapshot: the camera thread may replace self.target at any time.
        tgt = self.target
        if not self.tracking or not self._is_fresh(tgt):
            return
        tr = self.cfg["track"]
        use_prediction = tr.get("source", "predicted") == "predicted"
        x_key, y_key = ("predicted_x_px", "predicted_y_px") if use_prediction else ("x_px", "y_px")
        x = tgt.get(x_key, tgt["x_px"])
        y = tgt.get(y_key, tgt["y_px"])
        errors = {
            "yaw": x - tr["aim_x_px"],
            "pitch": y - tr["aim_y_px"],
        }
        for name, err in errors.items():
            ax = self.axis[name]
            if not (ax["online"] and ax["torque"]) or abs(err) < tr["deadband_px"]:
                continue
            step = max(-tr["max_step"], min(tr["max_step"], tr["kp"] * err))
            if self.cfg["axes"][name]["invert"]:
                step = -step
            goal = self.clamp(name, ax["pos"] + step)
            if goal is not None and goal != ax["goal"]:
                try:
                    self._write_goal(name, goal)
                except NoReply:
                    pass

    # -- camera thread ----------------------------------------------------------

    def _camera_loop(self) -> None:
        url = self.cfg["camera_url"].rstrip("/") + "/api/status"
        with httpx.Client(timeout=0.5) as client:
            while not self._stop.is_set():
                try:
                    status = client.get(url).json()
                    self.camera_error = None
                    tgt = status.get("target") or {}
                    self.target = tgt
                    if tgt.get("detected") and tgt.get("track_state") == "TRACKING":
                        self.target_at = time.monotonic()
                    cam = status.get("camera") or {}
                    if cam.get("frame_width_px"):
                        self.cfg["frame_w"] = cam["frame_width_px"]
                        self.cfg["frame_h"] = cam["frame_height_px"]
                except Exception as exc:
                    self.camera_error = f"camera service: {exc.__class__.__name__}"
                    self.target = None
                time.sleep(1 / 15)

    def _is_fresh(self, tgt: dict[str, Any] | None) -> bool:
        return (
            tgt is not None and bool(tgt.get("detected")) and tgt.get("track_state") == "TRACKING"
            and tgt.get("x_px") is not None and time.monotonic() - self.target_at < TARGET_STALE_S
        )

    def target_fresh(self) -> bool:
        return self._is_fresh(self.target)

    # -- commands ---------------------------------------------------------------

    def _require_online(self, name: str) -> dict[str, Any]:
        if name not in self.axis:
            raise HTTPException(404, f"unknown axis {name}")
        ax = self.axis[name]
        if not self.bus.is_open or not ax["online"]:
            raise HTTPException(409, f"{name} servo is offline")
        return ax

    def set_torque(self, name: str, on: bool) -> None:
        with self.lock:
            ax = self._require_online(name)
            sid = self.cfg["axes"][name]["id"]
            try:
                if on:
                    if self.estopped:
                        raise HTTPException(409, "clear E-stop first")
                    pos = ax["pos"]
                    if self.clamp(name, pos) != pos:
                        raise HTTPException(409, f"{name} is outside its limits; move it by hand first")
                    self.bus.write(sid, StsBus.REG_GOAL, int(pos).to_bytes(2, "little"))
                    self.bus.write(sid, StsBus.REG_ACCEL, bytes([self.cfg["servo_accel"]]))
                    self.bus.write(sid, StsBus.REG_SPEED, int(self.cfg["servo_speed"]).to_bytes(2, "little"))
                    ax["goal"] = pos
                self.bus.write(sid, StsBus.REG_TORQUE, bytes([1 if on else 0]))
                ax["torque"] = on
            except NoReply as exc:
                raise HTTPException(502, str(exc)) from exc
            if not on:
                self.tracking = False

    def move(self, name: str, counts: float | None = None, delta: float | None = None) -> int:
        with self.lock:
            ax = self._require_online(name)
            if not ax["torque"]:
                raise HTTPException(409, f"{name} torque is off")
            base = ax["goal"] if ax["goal"] is not None else ax["pos"]
            want = counts if counts is not None else base + (delta or 0)
            goal = self.clamp(name, want)
            assert goal is not None
            try:
                self._write_goal(name, goal)
            except NoReply as exc:
                raise HTTPException(502, str(exc)) from exc
            return goal

    def set_limit(self, name: str, which: str, value: int | None) -> None:
        with self.lock:
            ax_cfg = self.cfg["axes"][name]
            if which == "clear":
                ax_cfg["min"] = ax_cfg["max"] = None
                ax = self.axis[name]
                ax["provisional"] = None
                save_config(self.cfg)
                return
            if value is None:
                value = self._require_online(name)["pos"]
            other = ax_cfg["max" if which == "min" else "min"]
            current = self.limits(name) or (0, COUNTS_PER_REV - 1)
            new = (value, other if other is not None else current[1]) if which == "min" else (
                other if other is not None else current[0], value)
            if new[0] >= new[1]:
                raise HTTPException(
                    400,
                    f"min must be below max (got {new[0]}..{new[1]}). If the travel crosses the "
                    "encoder zero (4095->0), re-seat the horn so the range doesn't wrap.",
                )
            ax_cfg["min"], ax_cfg["max"] = new
            save_config(self.cfg)

    def set_invert(self, name: str, invert: bool) -> None:
        with self.lock:
            self.cfg["axes"][name]["invert"] = invert
            save_config(self.cfg)

    def set_track(self, on: bool) -> None:
        with self.lock:
            if on:
                if self.estopped:
                    raise HTTPException(409, "clear E-stop first")
                missing = [n for n in self.AXES if not (self.axis[n]["online"] and self.axis[n]["torque"])]
                if missing:
                    raise HTTPException(409, f"enable torque on {', '.join(missing)} first")
            self.tracking = on

    def update_track_params(self, params: dict[str, float]) -> None:
        with self.lock:
            bounds = {"kp": (0, 3), "deadband_px": (0, 100), "max_step": (1, 200),
                      "aim_x_px": (0, 4000), "aim_y_px": (0, 4000)}
            for key, value in params.items():
                if key not in bounds or value is None:
                    continue
                lo, hi = bounds[key]
                self.cfg["track"][key] = min(max(float(value), lo), hi)
            save_config(self.cfg)

    def update_fire_params(self, pulse_ms: int | None, cooldown_ms: int | None) -> None:
        with self.lock:
            if pulse_ms is not None:
                self.cfg["fire"]["pulse_ms"] = int(min(max(pulse_ms, 20), 1000))
            if cooldown_ms is not None:
                self.cfg["fire"]["cooldown_ms"] = int(min(max(cooldown_ms, 300), 10000))
            save_config(self.cfg)

    def estop(self) -> None:
        with self.lock:
            self.estopped = True
            self.tracking = False
            self.armed_until = 0.0
            self.fire.off()
            if self.bus.is_open:
                for name in self.AXES:
                    try:
                        self.bus.write(self.cfg["axes"][name]["id"], StsBus.REG_TORQUE, b"\x00")
                        self.axis[name]["torque"] = False
                    except (NoReply, serial.SerialException, OSError):
                        pass
            log.warning("E-STOP")

    def clear_estop(self) -> None:
        with self.lock:
            self.estopped = False

    def arm(self, on: bool) -> None:
        with self.lock:
            if on:
                if self.estopped:
                    raise HTTPException(409, "clear E-stop first")
                if not self.fire.available:
                    raise HTTPException(409, self.fire.error or "fire output unavailable")
            self.armed_until = time.monotonic() + ARM_TIMEOUT_S if on else 0.0

    def shoot(self) -> None:
        with self.lock:
            now = time.monotonic()
            if self.estopped:
                raise HTTPException(409, "E-stop is active")
            if now >= self.armed_until:
                raise HTTPException(409, "not armed")
            if not self.fire.available:
                raise HTTPException(409, self.fire.error or "fire output unavailable")
            wait = self.cfg["fire"]["cooldown_ms"] / 1000 - (now - self.last_fire)
            if wait > 0:
                raise HTTPException(429, f"cooldown {wait:.1f}s")
            self.fire.pulse(self.cfg["fire"]["pulse_ms"])
            self.last_fire = now
            self.shots += 1
            self.armed_until = now + ARM_TIMEOUT_S
            log.warning("FIRE pulse %d ms on GPIO%d (shot %d)", self.cfg["fire"]["pulse_ms"],
                        self.fire.gpio, self.shots)

    # -- state ------------------------------------------------------------------

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            self.last_page_seen = time.monotonic()
            now = time.monotonic()
            axes = {}
            for name in self.AXES:
                ax = self.axis[name]
                ax_cfg = self.cfg["axes"][name]
                lim = self.limits(name)
                axes[name] = {
                    **{k: v for k, v in ax.items() if k != "provisional"},
                    "id": ax_cfg["id"], "invert": ax_cfg["invert"],
                    "min": lim[0] if lim else None, "max": lim[1] if lim else None,
                    "limits_saved": ax_cfg["min"] is not None and ax_cfg["max"] is not None,
                    "deg": None if ax["pos"] is None else round(ax["pos"] * 360 / COUNTS_PER_REV, 1),
                }
            return {
                "bus": {"port": self.cfg["serial_port"], "baud": self.cfg["baud"],
                        "open": self.bus.is_open, "error": self.bus_error},
                "axes": axes,
                "camera": {"error": self.camera_error, "w": self.cfg["frame_w"], "h": self.cfg["frame_h"]},
                "target": self.target, "target_fresh": self.target_fresh(),
                "tracking": self.tracking, "track": self.cfg["track"], "estopped": self.estopped,
                "fire": {
                    "gpio": self.fire.gpio, "available": self.fire.available, "error": self.fire.error,
                    "armed": now < self.armed_until,
                    "armed_left_s": max(0.0, round(self.armed_until - now, 1)),
                    "cooldown_left_s": max(0.0, round(self.cfg["fire"]["cooldown_ms"] / 1000 - (now - self.last_fire), 1)),
                    "pulse_ms": self.cfg["fire"]["pulse_ms"], "cooldown_ms": self.cfg["fire"]["cooldown_ms"],
                    "shots": self.shots,
                },
            }


# --------------------------------------------------------------------------- web app

turret = Turret()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    turret.start()
    yield
    turret.shutdown()


app = FastAPI(title="BalloonTrack turret", lifespan=lifespan)


class TorqueReq(BaseModel):
    axis: str  # yaw | pitch | all
    on: bool


class MoveReq(BaseModel):
    axis: str
    counts: float | None = None
    delta: float | None = None


class LimitReq(BaseModel):
    axis: str
    which: str  # min | max | clear
    value: int | None = None  # None = current position


class FlagReq(BaseModel):
    on: bool


class InvertReq(BaseModel):
    axis: str
    invert: bool


class TrackParams(BaseModel):
    kp: float | None = None
    deadband_px: float | None = None
    max_step: float | None = None
    aim_x_px: float | None = None
    aim_y_px: float | None = None


class FireParams(BaseModel):
    pulse_ms: int | None = None
    cooldown_ms: int | None = None


def _axis_names(axis: str) -> tuple[str, ...]:
    if axis == "all":
        return Turret.AXES
    if axis not in Turret.AXES:
        raise HTTPException(404, f"unknown axis {axis}")
    return (axis,)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/video")
async def video() -> StreamingResponse:
    client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, read=None))
    req = client.build_request("GET", turret.cfg["camera_url"].rstrip("/") + "/api/preview/color")
    try:
        upstream = await client.send(req, stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        raise HTTPException(502, f"camera service unreachable: {exc}") from exc

    async def relay():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    return StreamingResponse(relay(), media_type=upstream.headers.get("content-type"))


@app.get("/api/state")
def state() -> dict:
    return turret.snapshot()


@app.post("/api/torque")
def torque(req: TorqueReq) -> dict:
    for name in _axis_names(req.axis):
        turret.set_torque(name, req.on)
    return turret.snapshot()


@app.post("/api/move")
def move(req: MoveReq) -> dict:
    goal = turret.move(_axis_names(req.axis)[0], req.counts, req.delta)
    return {"goal": goal}


@app.post("/api/center")
def center() -> dict:
    for name in Turret.AXES:
        lim = turret.limits(name)
        if lim:
            turret.move(name, counts=(lim[0] + lim[1]) / 2)
    return turret.snapshot()


@app.post("/api/limits")
def limits(req: LimitReq) -> dict:
    if req.which not in ("min", "max", "clear"):
        raise HTTPException(400, "which must be min, max or clear")
    turret.set_limit(_axis_names(req.axis)[0], req.which, req.value)
    return turret.snapshot()


@app.post("/api/invert")
def invert(req: InvertReq) -> dict:
    turret.set_invert(_axis_names(req.axis)[0], req.invert)
    return turret.snapshot()


@app.post("/api/track")
def track(req: FlagReq) -> dict:
    turret.set_track(req.on)
    return turret.snapshot()


@app.post("/api/track/params")
def track_params(req: TrackParams) -> dict:
    turret.update_track_params(req.model_dump())
    return turret.snapshot()


@app.post("/api/estop")
def estop() -> dict:
    turret.estop()
    return turret.snapshot()


@app.post("/api/estop/clear")
def estop_clear() -> dict:
    turret.clear_estop()
    return turret.snapshot()


@app.post("/api/fire/arm")
def fire_arm(req: FlagReq) -> dict:
    turret.arm(req.on)
    return turret.snapshot()


@app.post("/api/fire/params")
def fire_params(req: FireParams) -> dict:
    turret.update_fire_params(req.pulse_ms, req.cooldown_ms)
    return turret.snapshot()


@app.post("/api/fire")
def fire() -> dict:
    turret.shoot()
    return turret.snapshot()


if __name__ == "__main__":
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8100)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
