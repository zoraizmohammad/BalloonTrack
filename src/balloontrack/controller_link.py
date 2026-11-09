from __future__ import annotations

from dataclasses import dataclass
import hashlib
import struct

from .protocol import Frame, FrameDecoder, MessageType, SessionGuard, encode


SIMULATED_PROFILE_DIGEST = hashlib.sha256(b"balloontrack simulated controller v1").digest()
LINK_TIMEOUT_MS = 300
LEASE_TIMEOUT_MS = 100
TARGET_TIMEOUT_MS = 100


@dataclass(frozen=True)
class ControllerTelemetry:
    state: str
    blocker_bits: int
    session: int
    boot_id: int
    commanded_yaw_deg: float | None
    commanded_pitch_deg: float | None
    rejected_frames: int
    last_ack: bool | None


class SimulatedController:
    """Protocol-speaking controller with no physical device or driver dependency."""

    def __init__(self, profile_digest: bytes = SIMULATED_PROFILE_DIGEST) -> None:
        if len(profile_digest) != 32:
            raise ValueError("profile digest must contain 32 bytes")
        self.profile_digest = profile_digest
        self.decoder = FrameDecoder()
        self.guard = SessionGuard()
        self.boot_id = 1
        self._session_counter = 0
        self._out_sequence = 0
        self._next_lease_id = 0
        self._disarm()
        self.link_deadline_ms = 0
        self.digest_matches = False
        self.rejected_commands = 0

    def _disarm(self) -> None:
        self.state = 0
        self.lease_id = 0
        self.lease_deadline_ms = 0
        self.target_deadline_ms = 0
        self.commanded_yaw_mdeg: int | None = None
        self.commanded_pitch_mdeg: int | None = None

    def reboot(self) -> None:
        self.boot_id += 1
        self.decoder = FrameDecoder()
        self.guard = SessionGuard()
        self._out_sequence = 0
        self.link_deadline_ms = 0
        self.digest_matches = False
        self._disarm()

    def _response(self, kind: MessageType, payload: bytes) -> bytes:
        self._out_sequence += 1
        return encode(Frame(kind, self.guard.session, self._out_sequence, payload))

    def _telemetry(self, now_ms: int) -> bytes:
        blockers = 4  # Physical outputs do not exist in the simulator.
        if now_ms >= self.link_deadline_ms:
            blockers |= 1
        if not self.digest_matches:
            blockers |= 2
        return self._response(MessageType.TELEMETRY, struct.pack("<BI", self.state, blockers))

    def _reject(self, reason: int) -> bytes:
        self.rejected_commands += 1
        return self._response(MessageType.ACK, bytes((0, reason)))

    def _expire(self, now_ms: int) -> None:
        if self.state and (
            now_ms >= self.link_deadline_ms
            or (self.target_deadline_ms and now_ms >= self.target_deadline_ms)
        ):
            self._disarm()

    def receive(self, data: bytes, now_ms: int) -> bytes:
        self._expire(now_ms)
        responses = bytearray()
        for frame in self.decoder.feed(data):
            if frame.type == MessageType.HELLO:
                if frame.session != 0 or frame.sequence != 0:
                    responses.extend(self._reject(1))
                    continue
                self._session_counter += 1
                self.guard.connect(self._session_counter)
                self._out_sequence = 0
                self._disarm()
                self.link_deadline_ms = 0
                self.digest_matches = False
                responses.extend(
                    self._response(
                        MessageType.HELLO_REPLY,
                        struct.pack("<III", self.boot_id, self.guard.session, 0),
                    )
                )
                responses.extend(self._telemetry(now_ms))
                continue
            if frame.type == MessageType.STOP:
                self._disarm()
                responses.extend(self._response(MessageType.ACK, b"\x01\x00"))
                responses.extend(self._telemetry(now_ms))
                continue
            if not self.guard.accept(frame):
                responses.extend(self._reject(1))
                continue
            if frame.type == MessageType.HEARTBEAT:
                self.link_deadline_ms = now_ms + LINK_TIMEOUT_MS
                responses.extend(self._response(MessageType.ACK, b"\x01\x00"))
            elif frame.type == MessageType.CONFIG_DIGEST:
                self._disarm()
                self.digest_matches = frame.payload == self.profile_digest
                responses.extend(
                    self._response(
                        MessageType.ACK,
                        b"\x01\x00" if self.digest_matches else b"\x00\x04",
                    )
                )
            elif frame.type == MessageType.MODE:
                mode = frame.payload[0]
                if mode == 0:
                    self._disarm()
                    responses.extend(self._response(MessageType.ACK, b"\x01\x00"))
                elif mode == 1 and self.digest_matches and now_ms < self.link_deadline_ms:
                    self._disarm()
                    self.state = 1
                    responses.extend(self._response(MessageType.ACK, b"\x01\x00"))
                else:
                    responses.extend(self._reject(2))
            elif frame.type == MessageType.LEASE_REQUEST:
                if self.state != 1 or now_ms >= self.link_deadline_ms:
                    responses.extend(self._reject(3))
                else:
                    self._next_lease_id += 1
                    self.lease_id = self._next_lease_id
                    self.lease_deadline_ms = now_ms + LEASE_TIMEOUT_MS
                    responses.extend(
                        self._response(
                            MessageType.LEASE_GRANT,
                            struct.pack("<IH", self.lease_id, LEASE_TIMEOUT_MS),
                        )
                    )
            elif frame.type == MessageType.MOTION:
                lease_id, yaw, pitch, target_age_ms = struct.unpack("<IiiH", frame.payload)
                if (
                    self.state != 1
                    or now_ms >= self.link_deadline_ms
                    or lease_id == 0
                    or lease_id != self.lease_id
                    or now_ms >= self.lease_deadline_ms
                    or target_age_ms > TARGET_TIMEOUT_MS
                ):
                    responses.extend(self._reject(3))
                elif not (-45000 <= yaw <= 45000 and -15000 <= pitch <= 15000):
                    responses.extend(self._reject(5))
                else:
                    self.commanded_yaw_mdeg = yaw
                    self.commanded_pitch_mdeg = pitch
                    self.target_deadline_ms = now_ms + TARGET_TIMEOUT_MS
                    self.lease_id = 0
                    responses.extend(self._response(MessageType.ACK, b"\x01\x00"))
            else:
                responses.extend(self._reject(2))
            responses.extend(self._telemetry(now_ms))
        return bytes(responses)

    def tick(self, now_ms: int) -> bytes:
        self._expire(now_ms)
        return self._telemetry(now_ms)


class InMemoryControllerLink:
    """Host-side v1 link that exchanges bytes only with a simulated controller."""

    def __init__(self, controller: SimulatedController | None = None) -> None:
        self.controller = controller or SimulatedController()
        self.decoder = FrameDecoder()
        self.guard = SessionGuard()
        self.session = 0
        self.boot_id = 0
        self._previous_session = 0
        self._out_sequence = 0
        self.lease_id = 0
        self._awaiting_hello = False
        self.state = "DISARMED"
        self.blocker_bits = 7
        self.commanded_yaw_deg: float | None = None
        self.commanded_pitch_deg: float | None = None
        self.rejected_frames = 0
        self.last_ack: bool | None = None

    def _ingest(self, data: bytes) -> None:
        for frame in self.decoder.feed(data):
            if frame.type == MessageType.HELLO_REPLY:
                boot_id, session, _capabilities = struct.unpack("<III", frame.payload)
                if (
                    not self._awaiting_hello
                    or not boot_id
                    or not session
                    or session == self._previous_session
                    or frame.session != session
                ):
                    self.rejected_frames += 1
                    continue
                self.guard.connect(session)
                self.session = session
                self.boot_id = boot_id
                self._awaiting_hello = False
            if not self.guard.accept(frame):
                self.rejected_frames += 1
                continue
            if frame.type == MessageType.LEASE_GRANT:
                self.lease_id, _ttl_ms = struct.unpack("<IH", frame.payload)
            elif frame.type == MessageType.ACK:
                self.last_ack = frame.payload[0] == 1
            elif frame.type == MessageType.TELEMETRY:
                state, self.blocker_bits = struct.unpack("<BI", frame.payload)
                self.state = {0: "DISARMED", 1: "TRACK_ONLY", 2: "MANUAL_UNLOADED", 6: "FAULT"}.get(
                    state, "UNAVAILABLE"
                )
                if state == 0:
                    self.commanded_yaw_deg = None
                    self.commanded_pitch_deg = None
            elif frame.type == MessageType.FAULT:
                self.state = "FAULT"
                self.lease_id = 0
        self.rejected_frames += self.decoder.rejected
        self.decoder.rejected = 0

    def _exchange(self, frame: Frame, now_ms: int) -> bool:
        self.last_ack = None
        self._ingest(self.controller.receive(encode(frame), now_ms))
        return self.last_ack is True

    def _command(self, kind: MessageType, payload: bytes, now_ms: int) -> bool:
        if not self.session:
            return False
        self._out_sequence += 1
        accepted = self._exchange(Frame(kind, self.session, self._out_sequence, payload), now_ms)
        if self.last_ack is None and kind != MessageType.LEASE_REQUEST:
            self.state = "DISARMED"
            self.lease_id = 0
            self.commanded_yaw_deg = None
            self.commanded_pitch_deg = None
        return accepted

    def connect(self, now_ms: int) -> None:
        self._previous_session = self.session
        self.session = 0
        self.boot_id = 0
        self.guard = SessionGuard()
        self.decoder = FrameDecoder()
        self._awaiting_hello = True
        self._out_sequence = 0
        self.lease_id = 0
        self.state = "DISARMED"
        self.commanded_yaw_deg = None
        self.commanded_pitch_deg = None
        self._exchange(Frame(MessageType.HELLO, 0, 0), now_ms)

    def heartbeat(self, now_ms: int) -> bool:
        return self._command(MessageType.HEARTBEAT, b"", now_ms)

    def configure(self, digest: bytes, now_ms: int) -> bool:
        if len(digest) != 32:
            raise ValueError("profile digest must contain 32 bytes")
        return self._command(MessageType.CONFIG_DIGEST, digest, now_ms)

    def track_only(self, now_ms: int) -> bool:
        return self._command(MessageType.MODE, b"\x01", now_ms)

    def lease(self, now_ms: int) -> int | None:
        self.lease_id = 0
        self._command(MessageType.LEASE_REQUEST, b"", now_ms)
        return self.lease_id or None

    def motion(self, yaw_deg: float, pitch_deg: float, target_age_ms: int, now_ms: int) -> bool:
        if not -2147483 <= yaw_deg <= 2147483 or not -2147483 <= pitch_deg <= 2147483:
            raise ValueError("angles must be finite and fit signed millidegrees")
        if not 0 <= target_age_ms <= 0xFFFF:
            raise ValueError("target age must fit uint16")
        payload = struct.pack(
            "<IiiH", self.lease_id, round(yaw_deg * 1000), round(pitch_deg * 1000), target_age_ms
        )
        accepted = self._command(MessageType.MOTION, payload, now_ms)
        self.lease_id = 0
        if accepted:
            self.commanded_yaw_deg = yaw_deg
            self.commanded_pitch_deg = pitch_deg
        return accepted

    def stop(self, now_ms: int) -> bool:
        self.lease_id = 0
        self.state = "DISARMED"
        self.commanded_yaw_deg = None
        self.commanded_pitch_deg = None
        self._out_sequence += 1
        return self._exchange(Frame(MessageType.STOP, self.session, self._out_sequence), now_ms)

    def poll(self, now_ms: int) -> ControllerTelemetry:
        self._ingest(self.controller.tick(now_ms))
        return ControllerTelemetry(
            self.state,
            self.blocker_bits,
            self.session,
            self.boot_id,
            self.commanded_yaw_deg,
            self.commanded_pitch_deg,
            self.rejected_frames
            + self.controller.rejected_commands
            + self.controller.decoder.rejected,
            self.last_ack,
        )
