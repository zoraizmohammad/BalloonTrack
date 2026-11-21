# Hardware assumptions and gates

The project targets the three-person ECE 655 team: Sulaiman Khydyr uulu, Ananya Agrawal, and Mohammad Zoraiz. Simulation and replay are software workflows. Nothing in this repository establishes physical safety.

## Active camera-only observation profile

The software profile added on 2026-11-21 uses one Pi host and one RGB/UVC camera, with a Logitech C270 identified by the supplied fabrication package. That camera identity, Pi OS/RAM, and negotiated modes remain unverified on connected hardware. The profile does not require SEN0581, BOX-3, ESP32, servo, depth calibration, or a laptop inference server. It never opens actuator outputs. It provides preview and diagnostics without model weights, but balloon recognition remains `MODEL_MISSING` until genuine balloon-trained weights and reviewed metadata are supplied. A fixed mount sees only its current field of view. Metric range is unavailable from a single arbitrary balloon image.

The table below records older hardware integration gates for the legacy project concept. Those components are **inactive in the camera-only profile**; leaving the scaffold in the repository does not make them part of observation deployment. Mechanical dimensions in the untracked fabrication package were not changed by the software migration.

| Item | Current status | Evidence required before physical use |
| --- | --- | --- |
| Host | Linux laptop during development; Raspberry Pi 5 proposed for deployment | Confirm machine, 64-bit OS, device paths, power and measured processing rate. |
| Webcam | UVC webcam; C270 is only a candidate | Confirm USB identity, negotiated resolution/frame rate/orientation; calibrate at that mode. |
| SEN0581 | Depth-only USB serial device; product nominal 100 × 100 at 20 fps, 0.15–1.5 m | Inspect sample code and exact device mode; capture raw packets; establish byte layout, depth units/type, invalid codes, geometry and actual timing. Real depth decoding and metric use remain blocked. |
| Color-depth registration | Separate sensors with unknown relative pose | Measure intrinsics and sensor-to-camera extrinsics, residuals and held-out error. No pixel-copying or resized alignment. |
| ESP32-S3-BOX-3 | Proposed controller; installed ESP-IDF and board revision unknown | Inspect actual SDK, board schematic, USB connector behavior, expansion pin availability and input/stop wiring. The firmware scaffold has no actuator I/O. |
| Yaw/pitch actuators | FEETECH STS3215 candidate; Miuzei PWM pitch fallback | Confirm purchases, adapter, voltage/current, IDs, register/SDK compatibility, mechanical interval, hard stops, feedback and calibrated limits. INJORA 360° continuous drive cannot give absolute yaw without an encoder loop. |
| Stock toy | Maxim Pro, unmodified stock foam-dart interface | Separately review rev/trigger actuation, supply, pins, endpoints, release behavior, fixture, containment, physical power disconnect and independent stop. No real shot driver exists. |

Unknown values stay unset. In particular, a software `verified` flag or a simulated measurement cannot satisfy a physical gate. Reconnect, calibration changes, and faults require disarming and fresh operator review.
