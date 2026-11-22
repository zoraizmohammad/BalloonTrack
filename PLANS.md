# BalloonTrack execution plan

## Repository review on 2026-11-08

- `README.md` was the only tracked file. `AGENTS.md`, the build brief, and `START_HERE.md` are untracked instructions and will not be staged.
- No dependencies, firmware, hardware profile, or tests existed before this work.
- The available Python 3.11.9 installation was outside the initial sandbox; it is now accessible. The PATH `python` points to a broken bundled Python 3.8.7, so commands below use the explicit 3.11 path.
- No physical device, measured calibration, servo variant, or pin map has been verified. An installed ESP-IDF v5.5 toolchain was found after the initial inspection and compiled the output-free scaffold for ESP32-S3.

## Slices

- [x] Seeded simulation, OpenCV detector and Kalman tracker, FastAPI status/MJPEG, connected dashboard, and virtual image-space platform response. Reacquisition after outliers is covered by a regression test.
- [x] Bounded SQLite/media recording, queued disk writer, isolated replay with source timestamps, manual labels, CSV export, and offline threshold search grouped by session.
- [x] Explicit UVC/video acquisition interfaces and negotiated-mode reporting. No live UVC device has been exercised. The real SEN0581 adapter remains blocked because its metadata layout and depth units are unverified.
- [x] Draft color-intrinsics wizard, validated immutable calibration profiles, activation/rollback, and synthetic 3D projection/association with device, resolution, time-skew and support gates. No physical metric profile exists.
- [x] Host/controller v1 frame codec and golden vectors, plus an output-free ESP-IDF safety core. Virtual motion uses the same framed protocol through an in-memory controller with session, lease, timeout, restart, and limit checks. There is no real serial transport or actuator driver.
- [x] Dataset review UI, manual positive/negative labels, offline tuning, summary metrics, deployment notes, frontend unit and browser tests.
- [x] Paused, seekable replay at recorded time with adjustable viewing speed; persistent detector revisions and rollback; provenance hashes in recordings and CSV export; offline image-space baseline comparison; and a simulation-only button state machine that permits one simulated action per fresh press. The dashboard controls call these backend operations.
- [x] Source timeline gap and timestamp-error markers, writer-drop counts, and calibration profile import/activation/rollback controls in the dashboard. A browser test exercises these controls; the calibration browser fixture is synthetic and route-mocked.
- [ ] Physical input/output integration, authenticated LAN deployment, controller ownership lock, sensor capture fixtures, genuine feedback, optional model workflow, matched physical experiments, and hardware-in-the-loop checks. Each remains gated by evidence and review. Native C safety tests and broader parser fuzzing also remain outstanding.

## Evidence and next step

The initial repository checks found no preexisting implementation to preserve. Commits `fa04720`, `197fb91`, `64114dd`, `7327da8`, `d6e3b76`, `eb4725c`, and `ae7c2dd` contain the simulator/API, recorded-data/calibration, connected-dashboard, output-free firmware, replay/authorization, framed virtual-controller, and expanded dashboard slices. The clean Windows venv installed `requirements.lock` and `pip install --no-deps -e .`. The latest complete host run, `pytest -q`, passed 37 tests with one Starlette/AnyIO deprecation warning; `black --check src tests tools` passed on 41 files and `mypy src/balloontrack` found no issues in 22 source files. After the virtual-source-clock correction, the dashboard's live Chrome suite passed four flows with one replay-only flow skipped for the simulation server. It exercised previews, config validation/apply/rollback, recording, source timeline, frame review, baseline comparison, simulated button press/release/rearm, and stop/disarm. The calibration profile browser flow and replay command-wiring flow use mocked routes; the live replay Chrome flow separately passed against a real replay backend. `npm.cmd test` passed six tests, and `npm.cmd run build` and `npm.cmd run lint` passed. Screenshots from the running simulator are in `dashboard/screenshots/`. The firmware protocol vector checker passed four fixtures. After exporting installed ESP-IDF v5.5, `idf.py build` completed for target esp32s3 and generated `balloontrack_controller.bin` (0x32c80 bytes). No flash or physical test occurred. Native C safety tests remain unrun without a host C compiler.

The next software step is to run the native C safety tests with an available host compiler, then add measured host timing diagnostics. The simulator currently gives color and depth the same source cadence; independent capture timing and sensor-fault toggles remain to be built. The next physical step is **manual, unloaded, with actuator power disconnected**: identify exact device and board revisions and capture genuine SEN0581 packets at measured distances. Establish packet metadata, units, invalid codes and timing before implementing real depth decoding. Continue with webcam/depth calibration and independent physical-stop review only after those inputs are known. No automatic flashing, movement or toy action is authorized. See `docs/hardware-validation.md`.

## Camera-only migration on 2026-11-21

- [x] Kept simulation/replay intact and added explicit `camera` CLI mode with independent `ObservationRuntime`. It opens only UVC capture; missing ESP32, BOX-3, SEN0581, and depth streams do not block API startup. Physical outputs remain unopened.
- [x] Added stable `/dev/v4l/by-id` preference, explicit path/index fallback, V4L2 on Linux, requested camera properties, negotiated/readback diagnostics, monotonic host receipt timestamps, one-frame handoff, read-failure reopen, and bounded shutdown.
- [x] Added an optional OpenCV DNN ONNX balloon detector with validated balloon class metadata, provenance fields, letterbox/ROI mapping, clipping and duplicate suppression. No genuine weights were supplied; the camera profile reports `MODEL_MISSING` while preview/recording remain available. No field accuracy or Pi throughput was measured.
- [x] Added visual IDs, selected-track retention, bounded prediction and time-based expiry. The dashboard shows camera/detector/visual states, annotated frame sequence, visual lock, null range, capture/inference/age/processing diagnostics, and clears the lock on transport loss. Color-only recordings use session schema version 3 without depth artifacts. Simulation detector comparison and legacy replay are blocked for camera recordings.
- [x] Documented the camera profile, evaluation handoff, Pi inspection and manual release steps. The separate fabrication archive's old generated device descriptions were recorded as stale and left untouched; no CAD geometry or checksums changed.

Local evidence: `python -m pytest -q` passed 46 tests with one Starlette/AnyIO deprecation warning, including a concurrent tuning/track-reset check; `black --check src tests tools` passed 43 files after formatting; `mypy src/balloontrack` found no issues in 23 source files; `npm.cmd test --prefix dashboard` passed 8 tests; `npm.cmd run build --prefix dashboard` and `git diff --check` passed. `npm.cmd run test:browser --prefix dashboard -- camera.pw.ts calibration.pw.ts` passed both Chrome flows against a Vite development server with mocked API responses. The actual camera CLI was started locally on Windows at port 8001; `/api/status` returned HTTP 200 with `NO_CAMERA`, `MODEL_MISSING`, `range_m: null`, and no physical interfaces, and `/` returned HTTP 200. No C270, Pi, or balloon-trained model was exercised.

Release packaging evidence: `git bundle create` and `git bundle verify` produced a complete local `main` bundle at `4097043`, before the separate fabrication archive was committed. `git ls-tree` found none of the untracked instruction/fabrication folders in that earlier commit. The supplied fabrication archive's 89 listed SHA-256 checksums were later verified with zero mismatches; its 90 files were added without regenerating them. No bundle was transferred to the Pi.

Unresolved hardware inputs: `balloon.local` did not resolve on DukeOpen or DukeVisitor from this laptop; no SSH session or Pi OS/Python/architecture/RAM inspection occurred. Confirm Pi Wi-Fi association and a reachable network path, then SSH as `balloon` with host-key verification. On the Pi, run the inspection commands in `docs/deployment.md`, identify the C270's stable V4L2 path and supported mode, resolve the dependency lock on the observed ARM/OS combination, and start the camera profile manually. Separately obtain reviewed balloon-trained weights/metadata and evaluate held-out real footage by condition before claiming recognition performance. No service, flash, movement, or shot output is part of this migration.

## Pi observation deployment on 2026-11-21

- [x] Connected to `balloon@172.28.3.90` on DukeVisitor after comparing the SSH Ed25519 fingerprint shown on the Pi. The Pi reports Debian 13, aarch64, Python 3.13.5, 7.9 GiB RAM, and 106 GiB free on `/`. `balloon.local` remained unneeded; the address may change with the network.
- [x] Identified the attached Logitech C270 as `/dev/v4l/by-id/usb-046d_C270_HD_WEBCAM_E080DDD0-video-index0`. `v4l2-ctl` lists 640x480 at 15 fps. No preexisting BalloonTrack release or virtual environment was found under the user's home directory.
- [x] Built `dashboard/dist` on Windows, verified a complete `e586891` Git bundle, transferred both to the Pi, and checked out `main` in `~/balloontrack/releases/e586891`. The separate configuration and data directories are `~/balloontrack/config` and `~/balloontrack/data`; the untracked instruction folder was excluded from the bundle.
- [x] Created a release-local Python 3.13 virtual environment and installed `requirements.lock` from available aarch64 wheels. `pip check` found no broken requirements. Pi `pytest -q` passed 46 tests with one Starlette/AnyIO deprecation warning.
- [x] Started the camera-only process manually with `nohup` (PID stored in `~/balloontrack/camera.pid`). The Pi returned HTTP 200 from `/api/status`; the laptop SSH tunnel returned HTTP 200 from `/` and `/api/status`, and `/api/preview/color` delivered 808938 bytes over a two-second `curl` interval before its expected streaming timeout. A status sample reported camera `OK`, V4L2, 640x480, negotiated 15 fps, and 15.0 host-received frames/s. This is an operational sample, not a throughput benchmark or visual recognition result.

No balloon-trained ONNX weights or metadata were supplied, so the detector correctly reports `MODEL_MISSING`, visual selection is absent, and range is null. No service, ESP32 connection, depth device, actuator, flash, or physical shot path was enabled. The dashboard could not be opened through the coding environment's browser host, though its HTTP and MJPEG endpoints were verified. The next executable step is to open the tunneled dashboard in the user's browser, inspect the live image and lighting, then record representative balloon and negative footage for model training/evaluation. See `docs/deployment.md` for start, stop, reconnect, and rollback commands.

## Initial motor-interface inventory on 2026-11-21

- [x] With the camera-only process still running, read-only `lsusb`, `/dev/serial/by-id`, `udevadm info`, and `ps` on the Pi found a QinHeng `1a86:55d3` USB Single Serial interface at `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B79029497-if00`, resolving to `/dev/ttyACM0`. This proves only that a USB serial interface is present; it does not identify the attached motor or validate wiring, supply, protocol, limits, or feedback.
- [ ] Obtain clear motor-label, adapter/driver, full wiring, supply, and mount photos plus the exact model and power ratings. Compare those with the vendor documentation, identify a physical disconnect and independent stop, and document a reviewed unloaded test profile before opening the interface or powering a motion test. No serial commands, GPIO writes, motor movement, or servo settings were attempted.

## Pi development checkout follow-up

- [x] Verified the running camera release through read-only `ps`, `GET /api/status`, and Git status. PID 2603 reported V4L2 capture at 640×480 and 15 fps. Frame IDs advanced from 45259 to 46303 across checks. The detector reported `MODEL_MISSING` and the release checkout was clean.
- [x] Added `receipt_to_preview_ms` to the development checkout's status API and sampled the result timestamp with its published frame metadata. The interval uses the host monotonic clock and ends when the annotated JPEG is encoded. This change was software-tested with a fake camera and remains undeployed.
- [x] Compiled the existing native tests using `cc -std=c11 -Wall -Wextra -Werror -Ifirmware/main firmware/main/protocol.c firmware/main/safety.c firmware/tests/test_native.c -o "$native_check/test_native"` with `native_check=$(mktemp -d)`. The executable exited 0.
- [x] In the development checkout's Python 3.13 venv, `.venv/bin/python -m pip check` passed, `.venv/bin/python -m pytest -q` passed all 46 tests with one Starlette/AnyIO deprecation warning after the editable install completed, and Black and mypy passed.

Next observation step is a visual inspection through the existing SSH tunnel, followed by representative positive and negative recordings. The electrical and mechanical safety review awaits the motor, adapter, wiring, supply, and mount evidence requested above.

## Detached pitch bench test

The following bench results were recorded in Pi development commit `968fc79`; they were not repeated during the Windows integration. The camera-only application still has no motor output path.

- [x] Assigned **pitch** to the tested FEETECH STS3215-12V on bus ID 1 at 1,000,000 baud through the FEETECH USB serial-bus adapter. The detached servo completed four nominal 60° out-and-back cycles in 20 seconds, with encoder readings of 760 and 82 counts at the endpoints. Torque was verified off afterward.
- [x] Assigned **yaw** to the second servo, reported connected by the operator.
- [x] Verified Yaw at bus ID 1 and 1,000,000 baud with Pitch disconnected. The read-only ping returned no error flags.
- [x] Assigned the isolated Yaw servo bus ID 2. Verified its ping and ID register, confirmed ID 1 was silent, and verified EEPROM relocked and torque off.
- [x] Rechecked Pitch on its own after reconnecting the USB adapter. Its ping and ID register confirmed ID 1, and ID 2 was silent.
- [x] Verified Pitch at ID 1 and Yaw at ID 2 on the shared bus after reconnection. Both pings returned clear status, both ID registers matched, and both torque registers read 0.
- [x] Bench-tested detached Yaw at ID 2. It completed four nominal 60° out-and-back cycles in 20 seconds. Encoder feedback started at 4078, reached 3398 on each outward leg, and finished at 4076. Verified torque off afterward.
- [ ] Verify the exact Yaw model and establish mounted axis calibration and limits.

### Camera-only red contour demo

Added an opt-in HSV contour detector for rounded red objects with the existing image-space Kalman tracker. Synthetic frames verified tracking, square rejection, ROI coordinates, and dropout prediction. The live C270 overlay still needs a check after restarting the Pi desktop preview with the local camera configuration.

## Pi code integration on Windows on 2026-11-22

- [x] Fetched the Pi workspace's two local commits into a review ref. The first commit was integrated after checks. The second Pi commit contained application changes plus the untracked-instruction files that must not be published; only its application, recording, and documentation changes were selected for the local branch. The original Pi commits remain intact in the Pi workspace.
- [x] Kept the red contour mode opt-in and explicitly labeled as a synthetic demo, exposed the recording page from the existing camera dashboard, and cleared its preview when status transport fails. Added focused synthetic and API tests for the demo and typed recording persistence, plus browser checks for the recording link and transport loss.
- [x] Windows `.venv/Scripts/python.exe -m pytest -q` passed 48 tests with one Starlette/AnyIO deprecation warning. Black checked 43 files; mypy found no issues in 23 source files. `npm.cmd test --prefix dashboard` passed 8 tests; `npm.cmd run lint --prefix dashboard` and `npm.cmd run build --prefix dashboard` passed. The Chrome browser checks for `camera.pw.ts` and `recordings.pw.ts` passed 2 tests after fixing a CSS rule that overrode the preview's `hidden` attribute. Firmware golden vectors all passed. An earlier full Python run performed alongside mypy/Black had one timing-sensitive simulation recording assertion; the affected test and a standalone full 46-test run passed before the second integration.

The Pi's running release remains at `e586891` and has not been changed or used for a physical motor test in this integration. The next software step is to deploy the reviewed camera code to a separate Pi release and visually inspect the red demo and recording flow with real footage. The red contour proposal cannot establish general balloon recognition. Mounted servo limits, model identity, supply, physical stop, and independent safety review remain physical gates.

## Camera console request on 2026-11-22

- [x] Reused the opt-in red contour demo and visual tracker. `camera --console` now prints camera/detector health, visual state, selected track ID, and measured or predicted image-center offsets in pixels, with state-change output and a one-second limit for advancing frames. It opens no new device interface and sends no actuator commands.
- [x] Verified the standard Raspberry Pi header map in official documentation: physical pin 40 is `GP21` and physical pin 11 is `GP17`. The user reports a button on pin 40, a relay on pin 11, a URT2 adapter with power on V1/GND, and professor review of the setup. The actual button circuit, relay load/active polarity, servo signal interface, model, voltage, mounted zero, travel limits, and stop behavior are not recorded in the repository. FEETECH's adapter and protocol references distinguish TTL and RS485 ports and multiple servo command sets.
- [x] Windows `.venv/Scripts/python.exe -m pytest -q` passed 49 tests with one Starlette/AnyIO deprecation warning, including a synthetic console formatting test. Black checked 45 files and mypy found no issues in 24 source files. No Pi capture or physical-control test of this new code has been performed yet.
- [ ] Keep relay and servo outputs disabled until the reviewed wiring and exact model/protocol, supply, button/relay polarity and load, mounted limits, and independent stop are recorded in an explicit physical profile. The next executable software step is to deploy a separate observation-only Pi release and verify `--console` with the live C270 and a controlled red-balloon scene. Pixel offsets are not calibrated yaw/pitch commands.
