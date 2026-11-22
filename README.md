# BalloonTrack

BalloonTrack is an ECE 655 classroom project by Sulaiman Khydyr uulu, Ananya Agrawal, and Mohammad Zoraiz. This repository currently runs a seeded black-balloon simulation with a live browser dashboard, OpenCV detection and Kalman tracking, an independent simulated depth view, bounded recording and replay, manual dataset labels, offline threshold search, and calibration/protocol tools. Virtual motion passes through a framed in-memory controller link with sequence, lease, timeout, reconnect, and disarm checks. The ESP32 firmware scaffold contains the matching frame codec and a software safety core. **No physical actuator or stock-toy output is implemented or enabled.**

An explicit **camera-only observation profile** now runs a USB/UVC RGB camera on the host without starting the simulated controller or any depth source. It serves the existing dashboard and can record color-only review sessions. A balloon-trained ONNX model and metadata must be supplied separately; without them the camera preview remains available and the detector reports `MODEL_MISSING`. No model weights or physical camera measurements are included. See [camera-only guide](docs/camera-only.md).

`BalloonTrack_Sender_RevA/` is the supplied, unchanged fabrication archive. Its offline assembly viewer and historical BOX-3/SEN0581 wiring documents are not the live camera application or the active Pi camera profile. The archive's source, generated geometry, notices, and checksums are preserved as received.

![Running simulator dashboard](dashboard/screenshots/live-simulator.png)

## Run the simulator

Use Python 3.11 and Node.js 22 or a compatible release. On Linux or Raspberry Pi OS:

```sh
make setup
make demo
```

On Windows PowerShell, where `python` may point to an unrelated installation:

```powershell
& 'C:\Users\mzora\AppData\Local\Programs\Python\Python311\python.exe' -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.lock
& .\.venv\Scripts\python.exe -m pip install --no-deps -e .
npm.cmd ci --prefix dashboard
npm.cmd run build --prefix dashboard
& .\.venv\Scripts\python.exe -m balloontrack.cli demo
```

Open <http://127.0.0.1:8000>. The host binds to localhost; LAN binding is rejected until authenticated deployment exists. `config/simulation.json` supplies the seed, image size, nominal loop rate, and data directory. The dashboard loads built assets from `dashboard/dist`, so rebuild after frontend edits. No devices are opened by simulation or replay.

## Run camera-only observation

After confirming the camera device, copy `config/camera.example.json` to a local configuration file and set `camera_device` to its `/dev/v4l/by-id/...-video-index0` path or an explicit `/dev/videoN` path/index. `auto` works only when exactly one camera candidate is found. The initial request is 640 × 480 at 15 fps; the dashboard reports the backend's negotiated readback and measured host receipt rate. With the existing environment and built dashboard:

```sh
.venv/bin/python -m balloontrack.cli camera --config config/camera.local.json
```

Add `--console` to print camera, detector, visual-track state, selected track ID, and measured or predicted image offsets in pixels. To try the explicitly labeled red contour demo, set `"red_contour_demo": true` in the local camera config. It is a color-based proposal, not a validated balloon model. Neither option opens GPIO, a relay, or a servo controller.

On this Windows development machine use `.venv\\Scripts\\python.exe` instead. Open <http://127.0.0.1:8000>. See [deployment](docs/deployment.md) for Pi inspection, release setup, SSH tunneling, and rollback. Camera mode remains observation-only even when a model is configured.

## Workflows

- **Live:** See color and separate simulated depth previews, measured image-space centroid, bounded prediction, virtual pan/tilt commands, measured processing rate, and blockers. The synthetic scene uses a virtual source clock based on frame number; the displayed processing rate comes from host receipt time. Virtual angles are illustrative commands, not calibrated platform angles or servo feedback. Stop/disarm is idempotent.
- **Record and review:** Use Sessions to start and stop a recording. Data stays under ignored `data/`; SQLite holds metadata and labels, while JPEG and compressed depth arrays hold media. The Sessions timeline shows missing frame IDs, source timestamp gaps or errors, and writer drops. The Dataset view lets a person mark visible target boxes or negative frames. Detector suggestions are not ground-truth labels. Session provenance marks synthetic recordings.
- **Replay:** Stop the demo and run `python -m balloontrack.cli replay SESSION_ID` (use the venv Python). Replay starts paused; the Sessions view provides play, pause, frame seeking, and 0.25–2× speed. Recorded timestamps drive the tracker even when playback speed changes. Replay never creates hardware drivers. Use `--data-dir PATH` if the recording is elsewhere.
- **Exercise simulated authorization:** The Live view has a simulation-only button. One fresh press while the synthetic scene is ready creates at most one simulated action; release and explicitly rearm tracking before trying again. Stop disarms. This sends no stock-toy or motor output.
- **Tune live settings:** The tuning panel stages edits until Apply. The backend saves immutable detector revisions; the history and Roll back operation restore a previous snapshot and disarm the virtual controller.
- **Export:** `GET /api/sessions/SESSION_ID/export.csv` downloads frame timestamps, recorded detections, manual labels, and recording provenance. `GET /api/datasets/frames?session_id=SESSION_ID` returns JSON metadata.
- **Tune offline:** After manually labeling positive and negative frames in at least two different sessions, run `python tools/tune.py --train TRAIN_ID --heldout HELDOUT_ID`. This evaluates threshold candidates by session and prints a report; it does not change the live profile.
- **Compare tracking baselines:** `GET /api/experiments/compare?session_id=SESSION_ID` runs latest observation, filtered estimate, and bounded prediction on the same recorded frames. Each is compared with a manually labeled future image position within a stated time-skew bound. Results are pixel errors and sample counts, not physical contact evidence.
- **Draft camera intrinsics:** Capture checkerboard images manually, then run `python tools/calibrate_color.py IMAGE_DIR --device-id ID --profile-id ID --corners 7 6 --square-m 0.02 --output draft.json`. The output is a color-only draft. Import its JSON in the dashboard's Calibration & tuning view or with `POST /api/calibration/profiles`, then activate or roll back a profile there or through `/api/calibration/activate/{profile_id}` and `/api/calibration/rollback`. Neither operation certifies metric depth or enables hardware.

## Checks

On Linux, `make test`, `make lint`, and `make build` run host, firmware-vector, and dashboard checks. On Windows, run the equivalent commands with `& .\.venv\Scripts\python.exe -m pytest -q`, `-m black --check src tests tools`, `-m mypy src/balloontrack`, `npm.cmd test --prefix dashboard`, `npm.cmd run lint --prefix dashboard`, `npm.cmd run build --prefix dashboard`, and `node firmware/tests/check_vectors.cjs` from the repository root. `npm.cmd run test:browser --prefix dashboard` requires Playwright Chromium and a running backend.

The firmware build is separate: activate the installed ESP-IDF environment and run `idf.py set-target esp32s3` and `idf.py build` in `firmware/`. **Do not flash this scaffold as a physical controller.** It has no serial task, pin mapping, button reader, motor driver, or stock-control driver. See [firmware/README.md](firmware/README.md), [hardware validation](docs/hardware-validation.md), [assumptions](docs/assumptions.md), and [deployment notes](docs/deployment.md).

## Current hardware gates

The SEN0581 packet metadata and depth units need genuine captures and vendor verification. Separate color/depth intrinsics and transforms, device identities, ESP32 board pin use, servo variants and limits, physical stop, and stock-control interfaces remain unverified. `config/hardware.template.json` lists unknowns and is deliberately not loaded. Hardware mode raises an error; simulation and replay continue to work. No physical movement, flashing, or toy action was performed during development. See [PLANS.md](PLANS.md) for actual test results and the next unloaded step, and [AI_USE.md](AI_USE.md) for assistance and provenance.
