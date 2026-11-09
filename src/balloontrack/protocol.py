from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import struct
import zlib


SYNC = b"\xb7\x54"
VERSION = 1
MAX_PAYLOAD = 256
FRAME_OVERHEAD = 18


class MessageType(IntEnum):
    HELLO = 1
    HELLO_REPLY = 2
    HEARTBEAT = 3
    LEASE_REQUEST = 4
    LEASE_GRANT = 5
    MOTION = 6
    STOP = 7
    ACK = 8
    TELEMETRY = 9
    FAULT = 10
    CONFIG_DIGEST = 11
    MODE = 12


PAYLOAD_LENGTH = {1: 0, 2: 12, 3: 0, 4: 0, 5: 6, 6: 14, 7: 0, 8: 2, 9: 5, 10: 2, 11: 32, 12: 1}


@dataclass(frozen=True)
class Frame:
    type: MessageType
    session: int
    sequence: int
    payload: bytes = b""

    def __post_init__(self) -> None:
        if len(self.payload) != PAYLOAD_LENGTH[self.type]:
            raise ValueError("wrong payload length")
        if not 0 <= self.session <= 0xFFFFFFFF or not 0 <= self.sequence <= 0xFFFFFFFF:
            raise ValueError("session and sequence must be uint32")


def encode(frame: Frame) -> bytes:
    body = (
        struct.pack(
            "<BBHII", VERSION, frame.type, len(frame.payload), frame.session, frame.sequence
        )
        + frame.payload
    )
    return SYNC + body + struct.pack("<I", zlib.crc32(body))


class FrameDecoder:
    def __init__(self) -> None:
        self.buffer = bytearray()
        self.rejected = 0

    def feed(self, data: bytes) -> list[Frame]:
        frames: list[Frame] = []
        for byte in data:
            self.buffer.append(byte)
            if len(self.buffer) > FRAME_OVERHEAD + MAX_PAYLOAD:
                del self.buffer[0]
                self.rejected += 1
            while len(self.buffer) >= 2:
                if self.buffer[:2] != SYNC:
                    del self.buffer[0]
                    self.rejected += 1
                    continue
                if len(self.buffer) < 6:
                    break
                version, kind, length = struct.unpack_from("<BBH", self.buffer, 2)
                if version != VERSION or length > MAX_PAYLOAD or PAYLOAD_LENGTH.get(kind) != length:
                    del self.buffer[0]
                    self.rejected += 1
                    continue
                total = FRAME_OVERHEAD + length
                if len(self.buffer) < total:
                    break
                body = self.buffer[2 : total - 4]
                expected = struct.unpack_from("<I", self.buffer, total - 4)[0]
                if zlib.crc32(body) != expected:
                    del self.buffer[0]
                    self.rejected += 1
                    continue
                _, _, _, session, sequence = struct.unpack_from("<BBHII", self.buffer, 2)
                frames.append(
                    Frame(MessageType(kind), session, sequence, bytes(self.buffer[14 : total - 4]))
                )
                del self.buffer[:total]
        return frames


class SessionGuard:
    def __init__(self) -> None:
        self.session = 0
        self.last_sequence = 0

    def connect(self, session: int) -> None:
        if session == 0:
            raise ValueError("session must be nonzero")
        self.session = session
        self.last_sequence = 0

    def accept(self, frame: Frame) -> bool:
        if frame.type == MessageType.STOP:
            return True
        if (
            frame.session != self.session
            or frame.session == 0
            or frame.sequence <= self.last_sequence
        ):
            return False
        self.last_sequence = frame.sequence
        return True
