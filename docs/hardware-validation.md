# Hardware validation sequence

These are manual gates for a supervised, contained test area. Software development and automated tests do not perform them.

On the standard Raspberry Pi 40-pin header, physical pin 40 maps to `GP21` and physical pin 11 maps to `GP17`, according to the Raspberry Pi pinout. This identifies labels only. The user's reported URT2 adapter supports both TTL and RS485 servo connections; its `V1` and `GND` labels do not identify the servo signal connector or the attached servo models. The button circuit, relay load and active polarity, servo supply, exact models, mounted limits, and independent stop must be recorded before connecting GPIO or serial writes in this application. The camera-only profile remains observation-only.

1. Record exact board, sensor, servo, adapter and toy revisions; inspect wiring against the board and vendor schematics. Identify a physical power disconnect and independent stop before power-up.
2. With actuator power disconnected, verify the main BOX-3 programming/data connector, host port stability, boot/reset behavior, firmware version, and a disarmed handshake. Check that stale, duplicate, delayed and cross-session commands are rejected on the actual serial link.
3. Capture genuine SEN0581 packets in each intended mode. Verify raw field layout, checksum, units, invalid codes, frame timing, and distance against measured targets. Keep the raw capture private or scrub it before sharing.
4. Calibrate webcam intrinsics, depth rays or equivalent model, sensor-to-camera transform, and camera-to-platform transform. Record residuals and held-out measured locations. Confirm overlap and minimum valid support on a black balloon.
5. With the toy unloaded and physically disconnected from its controls, identify servo IDs without EEPROM writes, review adapter supply and protocol, check direction, hard stops, forbidden sectors and true feedback. Enable only bounded unloaded motion through an explicit reviewed profile.
6. Test physical stop and watchdog behavior with independent observation of the platform. Check link loss, host crash, MCU reset, input stuck at boot, and power loss. A software acknowledgment is not measured movement.
7. Review stock control endpoints and release behavior separately. A responsible operator must document fixture and containment. Only then may a physical output implementation be considered; it remains absent here.

For each step record who performed it, date, hardware IDs, configuration revision, measured result, failures and raw evidence location. A pass in one step does not imply a pass in later steps.
