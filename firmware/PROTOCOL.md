# Host–controller protocol v1

This protocol is owned by BalloonTrack. It is unrelated to the SEN0581 or any servo bus. All integers are little-endian. No physical output implementation is supplied.

## Frame

`B7 54 | version:u8=1 | type:u8 | payload_length:u16 (0..256) | session:u32 | sequence:u32 | payload | crc32:u32`

The maximum frame is 274 bytes. CRC-32/IEEE (reflected polynomial `0xEDB88320`, initial/final XOR `0xFFFFFFFF`) covers the bytes from `version` through the payload; the sync bytes and CRC field are excluded. A decoder uses a bounded buffer and slides one byte on malformed input to resynchronize. Unknown versions/types and wrong payload lengths are rejected. Protocol debug text must not be mixed into this stream.

| Type | Code | Direction | Payload |
| --- | ---: | --- | --- |
| HELLO | 1 | host → MCU | empty, session=0, sequence=0 |
| HELLO_REPLY | 2 | MCU → host | boot_id:u32, new_session:u32, capability_bits:u32 |
| HEARTBEAT | 3 | host → MCU | empty |
| LEASE_REQUEST | 4 | host → MCU | empty |
| LEASE_GRANT | 5 | MCU → host | lease_id:u32, ttl_ms:u16 |
| MOTION | 6 | host → MCU | lease_id:u32, yaw_mdeg:i32, pitch_mdeg:i32, target_age_ms:u16 |
| STOP | 7 | host → MCU | empty |
| ACK | 8 | MCU → host | accepted:u8 (0/1), reason:u8 |
| TELEMETRY | 9 | MCU → host | state:u8, blocker_bits:u32 |
| FAULT | 10 | MCU → host | code:u16 |
| CONFIG_DIGEST | 11 | host → MCU | 32 raw SHA-256 digest bytes |
| MODE | 12 | host → MCU | mode:u8 (0 DISARMED, 1 TRACK_ONLY, 2 MANUAL_UNLOADED) |

`yaw_mdeg` and `pitch_mdeg` are platform angles, thousandths of a degree, not servo register units. Their allowed intervals are absent until measured and configured. `target_age_ms` is diagnostic input from the host, not proof of sensing freshness. No shot command exists in this protocol. ACK means parser/state-machine acceptance, not motion or toy action.

## Sessions and freshness

The MCU creates a nonzero unpredictable session ID and boot ID on each boot/HELLO; this is a requirement for the eventual transport integration, not implemented by an invented pin/driver here. HELLO or reconnect disarms and invalidates leases and prior sequence numbers. For the active session, host command sequences must increase strictly; duplicates, reordered and cross-session frames are rejected. STOP is processed idempotently after valid framing regardless of session/sequence so a stale host can still ask for a safe stop.

The MCU's own monotonic clock controls a 300 ms link deadline and a 100 ms lease lifetime. HEARTBEAT renews only the link deadline. LEASE_REQUEST gets a new lease ID while the link is healthy; the lease expires 100 ms after MCU issuance. MOTION requires the active session, strictly newer sequence, unexpired link and lease, matching lease ID, valid configured platform limits, and `target_age_ms ≤ 100`. A valid MOTION renews the separate target deadline for at most 100 ms. A delayed serial backlog cannot extend an expired lease by asserting a young host timestamp. Neither HEARTBEAT nor LEASE_REQUEST renews target freshness. Expired link/target freshness disarms and clears the pending request. Host and MCU clock values are never subtracted from each other.

Only one physical authorization press accepted while already READY may enter SHOT_ACTIVE. A held button at boot/reconnect or a press while unready is not queued; release then a fresh press is needed. The firmware application currently never enters READY or drives outputs because board pins, physical inputs, actuators and stock controls are unverified. The pure state-machine core permits explicit test inputs so these transitions can be checked without hardware.

## Message evolution

Version or type changes require a documented new schema and golden vectors. Unknown capabilities remain zero. The MCU must compare the host digest to its locally reviewed profile digest before a mode request; a matching hash does not itself certify hardware. The transport task must send HELLO_REPLY and ACK using a separate bounded transmit queue, and provide genuine boot/session randomness, input debounce, watchdog and physical output interfaces before hardware mode can be reviewed.
