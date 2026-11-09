import json
from pathlib import Path
import struct

import numpy as np
import pytest
from pydantic import ValidationError

from balloontrack.calibration import (
    CalibrationProfile,
    CameraIntrinsics,
    RigidTransform,
    project_depth_point,
    transform_point,
)
from balloontrack.depth import SEN0581DepthSource, independent_depth_quality
from balloontrack.protocol import Frame, FrameDecoder, MessageType, SessionGuard, encode


def test_protocol_golden_vectors_and_stream_resynchronization() -> None:
    fixtures = json.loads(
        (Path(__file__).parents[1] / "firmware" / "fixtures" / "protocol_v1.json").read_text()
    )
    decoder = FrameDecoder()
    for vector in fixtures["vectors"]:
        frame = Frame(
            MessageType(vector["type"]),
            vector["session"],
            vector["sequence"],
            bytes.fromhex(vector["payload_hex"]),
        )
        assert encode(frame).hex() == vector["frame_hex"]
        wire = bytes.fromhex(vector["frame_hex"])
        assert decoder.feed(b"junk" + wire[:5]) == []
        assert decoder.feed(wire[5:]) == [frame]
    assert decoder.rejected >= 4


def test_protocol_rejects_corruption_oversize_and_stale_sequences() -> None:
    frame = Frame(MessageType.HEARTBEAT, 12, 1)
    corrupted = bytearray(encode(frame))
    corrupted[-1] ^= 0xFF
    decoder = FrameDecoder()
    assert decoder.feed(bytes(corrupted) + encode(frame)) == [frame]
    oversized = bytearray(encode(frame))
    struct.pack_into("<H", oversized, 4, 257)
    assert decoder.feed(bytes(oversized) + encode(frame)) == [frame]
    guard = SessionGuard()
    guard.connect(12)
    assert guard.accept(frame)
    assert not guard.accept(frame)
    assert not guard.accept(Frame(MessageType.HEARTBEAT, 11, 2))
    guard.connect(14)
    assert not guard.accept(frame)
    assert guard.accept(Frame(MessageType.STOP, 0, 0))


def test_depth_quality_does_not_invent_missing_range() -> None:
    depth = np.array([[0.5, np.nan], [2.0, 0.0]], dtype=np.float32)
    quality = independent_depth_quality(depth, np.ones((2, 2), bool))
    assert quality.valid_fraction == 0.5
    assert quality.median_range_m == pytest.approx(1.25)
    assert independent_depth_quality(depth, np.zeros((2, 2), bool)).median_range_m is None
    with pytest.raises(RuntimeError, match="blocked"):
        SEN0581DepthSource()


def test_calibration_checks_geometry_and_device_compatibility() -> None:
    color = CameraIntrinsics(
        device_id="uvc-A",
        width_px=640,
        height_px=480,
        focal_x_px=500,
        focal_y_px=500,
        center_x_px=320,
        center_y_px=240,
        distortion=[0, 0, 0, 0],
    )
    depth = CameraIntrinsics(
        device_id="depth-B",
        width_px=100,
        height_px=100,
        focal_x_px=80,
        focal_y_px=80,
        center_x_px=50,
        center_y_px=50,
        distortion=[0, 0, 0, 0],
    )
    transform = RigidTransform(
        from_frame="depth-B",
        to_frame="uvc-A",
        rotation_row_major=[1, 0, 0, 0, 1, 0, 0, 0, 1],
        translation_m=[0.1, 0, 0],
    )
    profile = CalibrationProfile(
        profile_id="test", color=color, depth=depth, depth_to_color=transform
    )
    assert not profile.metric_association_ready("uvc-A", "depth-B", (640, 480), (100, 100))
    assert np.allclose(project_depth_point(50, 50, 1, depth), [0, 0, 1])
    assert np.allclose(transform_point(np.array([0, 0, 1]), transform), [0.1, 0, 1])
    with pytest.raises(ValidationError):
        RigidTransform(
            from_frame="depth-B",
            to_frame="uvc-A",
            rotation_row_major=[2, 0, 0, 0, 1, 0, 0, 0, 1],
            translation_m=[0, 0, 0],
        )
    with pytest.raises(ValidationError):
        CalibrationProfile(
            profile_id="bad",
            color=color,
            depth=depth,
            depth_to_color=transform.model_copy(update={"to_frame": "wrong"}),
        )
