import json
from pathlib import Path
import struct

import pytest

from balloontrack.controller_link import (
    SIMULATED_PROFILE_DIGEST,
    InMemoryControllerLink,
    SimulatedController,
)
from balloontrack.protocol import Frame, FrameDecoder, MessageType, encode
from balloontrack.runtime import Runtime
from balloontrack.simulation import SimulatedScene


FIXTURES = Path(__file__).resolve().parents[1] / "firmware" / "fixtures" / "protocol_v1.json"


def ready_link() -> InMemoryControllerLink:
    link = InMemoryControllerLink()
    link.connect(0)
    assert link.heartbeat(1)
    assert link.configure(SIMULATED_PROFILE_DIGEST, 2)
    assert link.track_only(3)
    return link


def test_protocol_matches_firmware_golden_vectors() -> None:
    vectors = json.loads(FIXTURES.read_text(encoding="utf-8"))["vectors"]
    for vector in vectors:
        frame = Frame(
            MessageType(vector["type"]),
            vector["session"],
            vector["sequence"],
            bytes.fromhex(vector["payload_hex"]),
        )
        assert encode(frame).hex() == vector["frame_hex"]
        decoder = FrameDecoder()
        assert decoder.feed(bytes.fromhex(vector["frame_hex"])) == [frame]


def test_in_memory_exchange_and_timeouts_do_not_open_serial(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import serial

    def forbidden_serial(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("simulation opened a serial port")

    monkeypatch.setattr(serial, "Serial", forbidden_serial)
    link = ready_link()
    assert link.poll(4).state == "TRACK_ONLY"
    assert link.lease(5) == 1
    assert link.motion(12.5, -3.0, 20, 6)
    telemetry = link.poll(7)
    assert telemetry.commanded_yaw_deg == 12.5
    assert telemetry.commanded_pitch_deg == -3.0
    assert telemetry.blocker_bits & 4  # No physical outputs even after a valid request.
    assert link.poll(106).state == "DISARMED"
    assert link.poll(301).blocker_bits & 1


def test_delayed_backlog_duplicate_and_cross_session_rejected() -> None:
    link = ready_link()
    lease_id = link.lease(10)
    assert lease_id is not None
    delayed = encode(
        Frame(
            MessageType.MOTION,
            link.session,
            5,
            struct.pack("<IiiH", lease_id, 0, 0, 1),
        )
    )
    reply = link.controller.receive(delayed, 111)
    link._ingest(reply)
    assert link.last_ack is False
    assert link.poll(112).commanded_yaw_deg is None
    rejected = link.controller.rejected_commands
    link.controller.receive(delayed, 113)
    assert link.controller.rejected_commands == rejected + 1

    old_session = link.session
    link.connect(114)
    assert link.session != old_session
    assert link.poll(114).state == "DISARMED"
    link.controller.receive(encode(Frame(MessageType.HEARTBEAT, old_session, 100)), 115)
    assert link.controller.rejected_commands == rejected + 2


def test_rejected_digest_limits_and_stop() -> None:
    link = InMemoryControllerLink(SimulatedController())
    link.connect(0)
    assert not link.track_only(1)
    assert link.heartbeat(2)
    assert not link.configure(bytes(32), 3)
    assert not link.track_only(4)
    assert link.configure(SIMULATED_PROFILE_DIGEST, 5)
    assert link.track_only(6)
    assert link.lease(7)
    assert not link.motion(90, 0, 0, 8)
    assert link.poll(9).rejected_frames >= 2
    assert link.stop(10)
    assert link.stop(11)
    assert link.poll(12).state == "DISARMED"


def test_bounded_decoder_rejects_junk_and_bad_checksum() -> None:
    controller = SimulatedController()
    hello = encode(Frame(MessageType.HELLO, 0, 0))
    bad = bytearray(hello)
    bad[-1] ^= 0xFF
    assert controller.receive(b"x" * 1000 + bytes(bad[:6]), 0) == b""
    assert len(controller.decoder.buffer) <= 274
    assert controller.receive(bytes(bad[6:]) + hello[:4], 0) == b""
    response = controller.receive(hello[4:], 0)
    assert FrameDecoder().feed(response)[0].type == MessageType.HELLO_REPLY
    assert controller.decoder.rejected > 1000


def test_reboot_disarms_old_session_and_reconnects_with_new_boot_id() -> None:
    link = ready_link()
    first_boot = link.boot_id
    assert link.lease(4) is not None
    assert link.motion(10, 0, 1, 5)
    link.controller.reboot()
    assert not link.heartbeat(6)
    assert link.poll(7).state == "DISARMED"
    assert not link.motion(10, 0, 1, 8)
    link.connect(9)
    assert link.boot_id == first_boot + 1
    assert link.poll(10).state == "DISARMED"


def test_nonfinite_motion_is_rejected_before_encoding() -> None:
    link = ready_link()
    assert link.lease(4) is not None
    with pytest.raises(ValueError, match="finite"):
        link.motion(float("nan"), 0, 1, 5)
    with pytest.raises(ValueError, match="finite"):
        link.motion(0, float("inf"), 1, 5)


def test_runtime_virtual_motion_uses_link_and_reboot_disarms(tmp_path: Path) -> None:
    runtime = Runtime(data_dir=tmp_path)
    assert runtime.controller_link is not None
    scene = SimulatedScene()
    first = runtime.process(scene.frame(1, 0.1))
    assert first["controller"]["protocol_session"] > 0
    assert runtime.controller_link.commanded_yaw_deg == pytest.approx(
        first["controller"]["yaw_deg"], abs=0.01
    )
    runtime.controller_link.controller.reboot()
    after_reboot = runtime.process(scene.frame(2, 0.2))
    assert after_reboot["controller"]["state"] == "DISARMED"
    assert runtime.controller_link.commanded_yaw_deg is None
    with pytest.raises(ValueError, match="link is unavailable"):
        runtime.simulated_track()
    runtime.controller_link.connect(201)
    assert runtime.controller_link.heartbeat(201)
    assert runtime.controller_link.configure(SIMULATED_PROFILE_DIGEST, 201)
    runtime.simulated_track()
    recovered = runtime.process(scene.frame(3, 0.3))
    assert recovered["controller"]["protocol_session"] != first["controller"]["protocol_session"]
