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
- [x] Host/controller v1 frame codec and golden vectors, plus an output-free ESP-IDF safety core and simulator-side virtual response. There is no integrated serial transport or actuator driver.
- [x] Dataset review UI, manual positive/negative labels, offline tuning, summary metrics, deployment notes, frontend unit and browser tests.
- [ ] Physical input/output integration, authenticated LAN deployment, controller ownership lock, sensor capture fixtures, genuine feedback, optional model workflow, matched physical experiments, and hardware-in-the-loop checks. Each remains gated by evidence and review.

## Evidence and next step

The initial repository checks found no preexisting implementation to preserve. Commits `fa04720`, `197fb91`, and `64114dd` contain the simulator/API, recorded-data/calibration, and connected-dashboard slices. The clean Windows venv installed `requirements.lock` and `pip install --no-deps -e .`; `pytest -q` passed 18 tests with one Starlette/AnyIO deprecation warning, `black --check src tests tools` passed, and `mypy src/balloontrack` found no issues in 18 source files. The dashboard agent ran `npm.cmd run build`, `npm.cmd run lint`, `npm.cmd test` (5 tests), and `npm.cmd run test:browser` (1 Chrome flow) successfully against the running backend. The flow exercised previews, config validation and apply, recording, frame review, and stop/disarm; screenshots are in `dashboard/screenshots/`. The firmware protocol vector checker passed four fixtures. After exporting installed ESP-IDF v5.5, `idf.py build` completed for target esp32s3 and generated `balloontrack_controller.bin` (0x32c80 bytes). No flash or physical test occurred. Native C safety tests remain unrun without a host C compiler.

The next software step is to add a host-side compiler path for executing native C safety tests, then test replay timing, dropped-frame markers, and controller transport against bounded in-memory serial fixtures. The next physical step is **manual, unloaded, with actuator power disconnected**: identify exact device and board revisions and capture genuine SEN0581 packets at measured distances. Establish packet metadata, units, invalid codes and timing before implementing real depth decoding. Continue with webcam/depth calibration and independent physical-stop review only after those inputs are known. No automatic flashing, movement or toy action is authorized. See `docs/hardware-validation.md`.
