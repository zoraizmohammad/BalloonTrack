# BalloonTrack

**An ECE 655 research prototype for image-space balloon tracking and reproducible visual evaluation.**

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![OpenCV 4.12](https://img.shields.io/badge/OpenCV-4.12-5C3EE8?style=flat-square&logo=opencv&logoColor=white)](requirements.lock)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](src/balloontrack/api.py)
[![React and TypeScript](https://img.shields.io/badge/Dashboard-React%20%2B%20TypeScript-1677B5?style=flat-square&logo=react&logoColor=white)](dashboard/package.json)
[![Latest commit on main](https://img.shields.io/github/last-commit/zoraizmohammad/BalloonTrack/main?style=flat-square&label=Main%20updated)](https://github.com/zoraizmohammad/BalloonTrack/commits/main/)

**Project team** · Sulaiman Khydyr uulu, Ananya Agrawal, and Mohammad Zoraiz

[Run the simulator](#run-the-simulator) · [Dashboard views](#dashboard-views) · [System architecture](#system-architecture) · [Mathematical methods](#mathematical-methods) · [Evaluation](#evaluation) · [CAD and assembly](#cad-and-assembly) · [Repository map](#repository-map)

## Abstract

BalloonTrack measures and predicts the image position of a moving balloon. The simulator generates a seeded RGB scene and an independent synthetic depth stream. A contour detector proposes a centroid, and a constant-velocity Kalman filter estimates position and velocity. The research dashboard streams observations and supports recording, annotation, and baseline comparisons. The dark simulation console from the merged branch provides a focused view of the RGB stream and live tracking. A separate Raspberry Pi camera profile supports RGB preview, recording, and optional ONNX inference within a fixed field of view.

In a 450-frame synthetic run with a 120 ms prediction horizon, the median future-position errors on the same 432 frames were **12.52 px** for the latest centroid, **23.04 px** for the filtered current position, and **18.04 px** for the Kalman extrapolation. The simulator and camera profile use software-only and observation-only workflows, respectively. Field recognition and metric range remain unvalidated.


## Run the simulator

Use **Python 3.11**, **Node.js 22**, and npm. The default scene uses seed 7, a 640 × 480 RGB image, and a 15 Hz source clock. The packaged dashboard and API share a loopback server. [Simulation configuration](config/simulation.json)

```bash
git clone https://github.com/zoraizmohammad/BalloonTrack.git
cd BalloonTrack
make setup
make demo
```

Open **<http://127.0.0.1:8000>**. Choose **Simulation console** in the sidebar to open the dark view. Press **Ctrl+C** in the terminal to end the server.

For an existing checkout with dependencies installed, run `git pull --ff-only origin main`, then `make build` and `make demo` from the repository root.

<details>
<summary>Windows PowerShell setup</summary>

```powershell
py -3.11 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.lock
& .\.venv\Scripts\python.exe -m pip install --no-deps -e .
npm.cmd --prefix dashboard ci
npm.cmd --prefix dashboard run build
& .\.venv\Scripts\python.exe -m balloontrack.cli demo
```

</details>

## Dashboard views

| View | Local URL | What it shows |
| --- | --- | --- |
| **Research dashboard** | <http://127.0.0.1:8000/> | Live RGB and independent depth, calibration and tuning, recorded sessions, replay, and dataset evaluation |
| **Simulation console** | <http://127.0.0.1:8000/console> | The merged dark layout with annotated RGB, measured centroid, Kalman prediction, position uncertainty, and processing rate |

The simulation console is a read-only view served by the same FastAPI process. It streams the simulator's annotated JPEGs from `/api/preview/color` and polls `/api/status` for telemetry. The status frame number belongs to the telemetry sample. Each JPEG carries its own frame number and overlays. Use **Research dashboard** in the console header to return to recording and evaluation. [Merged console source](turret/static/index.html) · [Host API](src/balloontrack/api.py)

<details>
<summary>Research dashboard screenshot</summary>

![Research dashboard with color and independent depth previews and a Simulation console link in the sidebar](dashboard/screenshots/live-simulator.png)

*Figure 2. The research dashboard displays synthetic depth in its own sensor coordinates.*

</details>

## System architecture

```mermaid
flowchart LR
    Sim["Seeded RGB simulation"] --> Contours["Dark-contour detector"]
    Camera["USB RGB camera"] --> CameraDetector["ONNX or red-contour demo"]
    Contours --> Filter["Image-space Kalman tracking"]
    CameraDetector --> Filter
    SimDepth["Independent synthetic depth"] --> Host["FastAPI status and MJPEG"]
    Filter --> Host
    Filter --> Store["SQLite and media files"]
    SimDepth --> Store
    Store --> Replay["Source-time replay"]
    Replay --> Contours
    Store --> Review["Labels and baseline evaluation"]
    Review --> Host
    Host --> Dashboard["React dashboard"]
    Host --> Console["Dark simulation console"]
```

| Mode | Input and processing | Dashboard and data |
| --- | --- | --- |
| **Simulation** | Reproducible RGB and depth scenes, dark-contour detection, single-target filtering, and an in-memory controller protocol | Research dashboard and dark console. Live overlays, simulated controller state, recording, tuning, and diagnostics. |
| **Replay** | Recorded simulation frames and original source timestamps, processed again through the simulation detector and filter | Pause, play, seek, and 0.25×–2× speed. Tracking uses source time at every speed. |
| **Camera** | Latest frame from one USB/UVC RGB camera, optional ONNX inference or red-contour proposals, and visual track IDs | Annotated RGB preview, camera diagnostics, console status, and color-only recording. Range is unavailable. |

In simulation, the virtual controller checks frame integrity, session and sequence order, heartbeat and lease validity, and disarm state. Its displayed orientation is a software command. The ESP32 scaffold implements shared framing and state checks for software verification. [Protocol specification](firmware/PROTOCOL.md) · [Firmware scaffold](firmware/README.md)

The camera path uses a one-frame handoff to limit application-level queueing. The host timestamps each frame on receipt, and the preview embeds annotations from the exact frame it displays. The `receipt_to_preview_ms` field measures from host receipt through completion of the annotated JPEG. Exposure, network transfer, and browser rendering fall outside that interval. [Camera observation guide](docs/camera-only.md)

Use **Calibration & tuning** to stage detector changes, apply a new stored revision, or restore an earlier configuration. The same view can import a calibration profile as an immutable revision, activate it, and roll back to the previous profile. [Configuration store](src/balloontrack/config_store.py) · [Calibration store](src/balloontrack/calibration_store.py)

## Mathematical methods

### Synthetic trajectories and detection

For frame index $k$ at source rate $f_s$, let $t_k=k/f_s$. The simulator renders an ellipse in a $W \times H$ image with continuous center

```math
\begin{aligned}
u(t_k) &= W\,[0.50 + 0.27\sin(0.68t_k)], \\
v(t_k) &= H\,[0.48 + 0.18\sin(0.91t_k + 0.50)].
\end{aligned}
```

The default renderer draws at integer pixels, adds seeded intensity noise and a dark distractor, and periodically occludes the ellipse. It also generates a separate 100 × 100 depth field with random invalid samples and periodic full dropout. The simulator uses $t_k$ for tracking and host-monotonic time between processed frames for the dashboard rate. [Scene generator](src/balloontrack/simulation.py) · [Runtime](src/balloontrack/runtime.py)

The RGB detector thresholds grayscale intensity at $\tau=72$ by default, applies a 3 × 3 morphological opening and a 5 × 5 closing, then finds external contours. It retains the largest candidate within the configured area interval (350–25,000 px² by default) with circularity $C \ge 0.45$. For contour area $A$, perimeter $L$, and spatial moments $M_{ij}$,

```math
C = \frac{4\pi A}{L^2}, \qquad
\mathbf z =
\begin{bmatrix}M_{10}/M_{00} \\ M_{01}/M_{00}\end{bmatrix}.
```

Camera ONNX inference optionally crops to a region of interest, letterboxes into the model input, filters proposals by balloon-class score, and maps boxes back to source pixels. For scale $s$, padding vector $\mathbf p_{\mathrm{pad}}$, and crop origin $\mathbf o_{\mathrm{crop}}$, the inverse mapping is $\mathbf p_{\mathrm{image}}=(\mathbf p_{\mathrm{model}}-\mathbf p_{\mathrm{pad}})/s+\mathbf o_{\mathrm{crop}}$. Candidates are clipped to the crop and suppressed greedily when their intersection over union is at least 0.5. The red-contour demo is an optional HSV and shape heuristic. [Detector implementation](src/balloontrack/perception.py) · [Defaults](src/balloontrack/config.py)

### Kalman estimation and extrapolation

The state is $\mathbf x=[u,v,\dot u,\dot v]^\top$, with coordinates in pixels and velocities in pixels per second. For elapsed source time $\Delta t$ in seconds, the transition $F$ and observation matrix $H$ are

```math
F(\Delta t)=
\begin{bmatrix}
1&0&\Delta t&0\\
0&1&0&\Delta t\\
0&0&1&0\\
0&0&0&1
\end{bmatrix},
\qquad
H=
\begin{bmatrix}
1&0&0&0\\
0&1&0&0
\end{bmatrix}.
```

The implementation initializes position from the first centroid, velocity to zero, and $P_0=100I_4$. It uses $Q=\operatorname{diag}(4\Delta t,4\Delta t,16\Delta t,16\Delta t)$ and $R=25I_2$. [Kalman, 1960](https://cs-www.cs.yale.edu/homes/yry/readings/general/Kalman1960.pdf) · [OpenCV filter reference](https://docs.opencv.org/4.x/dd/d6a/classcv_1_1KalmanFilter.html)

```math
\begin{aligned}
\mathbf x^- &= F\mathbf x,& P^- &= FPF^\top + Q,\\
\mathbf r &= \mathbf z - H\mathbf x^-,& S &= HP^-H^\top + R,\\
K &= P^-H^\top S^{-1},&
\mathbf x^+ &= \mathbf x^- + K\mathbf r,\qquad P^+=(I-KH)P^- .
\end{aligned}
```

A detection with squared Mahalanobis distance $\mathbf r^\top S^{-1}\mathbf r>25$ is gated out of the correction. The filter carries forward its prediction through short detection gaps and resets when tolerance is exceeded. Camera mode associates candidates to predicted tracks by nearest image-space distance within an uncertainty-dependent gate. It keeps the selected ID until the track expires. [Tracking implementation](src/balloontrack/tracking.py)

The configured look-ahead $h$ defaults to 120 ms and is bounded to 0–500 ms. With $h$ in seconds, the image-space estimate and scalar position uncertainty are

```math
\widehat{\mathbf p}(t+h) =
\begin{bmatrix}u+h\dot u \\ v+h\dot v\end{bmatrix},
\qquad
\sigma_{\mathrm{position}}=\sqrt{P^+_{uu}+P^+_{vv}}.
```

### Depth and calibration

Simulation displays depth in its own sensor coordinates. Valid returns are finite, positive samples whose validity bit is set. The software reports a valid fraction and median in its independent depth utility. The live application leaves target range unavailable while the RGB and depth streams are unregistered. [Depth implementation](src/balloontrack/depth.py)

The calibration tool estimates color-camera intrinsics and distortion from multiple checkerboard views and reports reprojection RMS in pixels. For a reviewed two-sensor profile, the separate geometry utility undistorts a depth pixel to a ray $(x_n,y_n,1)$ and transforms a sample with axial depth $z_d$ into color coordinates.

```math
\mathbf p_d = z_d[x_n,y_n,1]^\top,\qquad
\mathbf p_c = R_{dc}\mathbf p_d + \mathbf t_{dc}.
```

Color intrinsics and distortion project $\mathbf p_c$ into the image. The utility filters for synchronized frames, positive depth, interior ROI support, and bounded depth spread, then reports the coordinate-wise median of retained points. The example installation uses separate synthetic views or a monocular camera. Metric RGB–depth association requires verified intrinsics, extrinsics, timing, and depth units. [Geometry utility](src/balloontrack/geometry.py) · [Calibration tool](tools/calibrate_color.py) · [Validation record](docs/hardware-validation.md)

## Evaluation

### Reproducible synthetic experiment

The December 3, 2026 run used source frames 1–450, seed 7, 15 Hz, 640 × 480 RGB, the default detector parameters, and a 120 ms horizon. A centroid was returned on **450 of 450 frames**. All three baselines were scored on the **432** frames with both a centroid and an accepted or reinitialized filter estimate. The error is $e_i=\lVert\widehat{\mathbf p}_i-\mathbf p(t_i+h)\rVert_2$ in pixels, where $\mathbf p(t_i+h)$ is the analytic ellipse center at exactly $t_i+h$.

| Estimate compared with the same future position | Samples | Median error | 95th percentile |
| --- | ---: | ---: | ---: |
| Latest detected centroid | 432 | **12.52 px** | **19.26 px** |
| Filtered current position | 432 | 23.04 px | 29.10 px |
| Kalman extrapolation | 432 | 18.04 px | 30.67 px |

The raw centroid had the lowest median and 95th-percentile errors on this trajectory. Relative to the filtered current position, extrapolation reduced median error and increased the 95th percentile. These results characterize one seeded scene and configuration. The number of returned centroids measures detector availability on these frames.

<details>
<summary>Reproduce the synthetic result from a configured checkout</summary>

```bash
.venv/bin/python - <<'PY'
from math import hypot, sin
from pathlib import Path

import numpy as np

from balloontrack.config import DetectorConfig, load_simulation_settings
from balloontrack.perception import detect_dark_balloon
from balloontrack.simulation import SimulatedScene
from balloontrack.tracking import ImageTracker

settings = load_simulation_settings(Path("config/simulation.json"))
config = DetectorConfig()
scene = SimulatedScene(settings.seed, settings.width_px, settings.height_px)
tracker = ImageTracker()
errors = {"Latest detection": [], "Kalman estimate": [], "Kalman prediction": []}
detections = 0

for frame_id in range(1, 451):
    t = frame_id / settings.frame_rate_hz
    frame = scene.frame(frame_id, t)
    observation = detect_dark_balloon(frame.color_bgr, config).target
    estimate = tracker.update(observation, t, config.prediction_ms)
    detections += observation is not None
    if observation is None or estimate is None:
        continue
    if estimate.state not in {"acquiring", "measured", "reacquiring"}:
        continue

    future = t + config.prediction_ms / 1000
    true_x = settings.width_px * (0.5 + 0.27 * sin(0.68 * future))
    true_y = settings.height_px * (0.48 + 0.18 * sin(0.91 * future + 0.5))
    positions = {
        "Latest detection": (observation.x_px, observation.y_px),
        "Kalman estimate": (estimate.x_px, estimate.y_px),
        "Kalman prediction": (estimate.predicted_x_px, estimate.predicted_y_px),
    }
    for name, (x, y) in positions.items():
        errors[name].append(hypot(x - true_x, y - true_y))

print(f"Detector returned a centroid on {detections}/450 frames")
for name, values in errors.items():
    median = np.median(values)
    p95 = np.percentile(values, 95)
    print(f"{name:18s} n={len(values)} median={median:.2f} px p95={p95:.2f} px")
PY
```

</details>

### Review recorded data

1. Open **Sessions**, start and stop a recording, and inspect the source timeline for missing frame IDs, timestamp gaps, and writer drops.
2. Open **Dataset & evaluation** and record a visible-target box or an explicit negative label. Keep unlabeled frames outside the metric denominators.
3. Export session records through the CSV endpoint. The dashboard summary reports detection presence on positive frames, false-positive rate on negative frames, and median distance from a detected centroid to the label-box center. The summary API also returns 95% Wilson intervals for the two rates. [Wilson, 1927](https://www.jhanley.biostat.mcgill.ca/c607/ch08/wilson_jasa_1927.pdf)
4. Select **Compare baselines** for a simulation session with visible labels. The comparison uses the nearest future label within 50 ms of $t+h$ and reports the count, median, and 95th-percentile error of each method. It can use different valid sample counts for different methods.
5. Use separate sessions for threshold selection and held-out scoring. The threshold tool selects the largest training recall minus false-positive rate and counts a positive only when the centroid falls inside the manual box. [Evaluation code](src/balloontrack/evaluation.py) · [Baseline comparison](src/balloontrack/experiments.py) · [Threshold search](src/balloontrack/tuning.py)

```bash
.venv/bin/python tools/tune.py --train TRAIN_SESSION_ID --heldout HELD_OUT_SESSION_ID
```

The default data directory is `data/`. SQLite stores session metadata, configuration and calibration provenance, source timestamps, and labels. JPEG files store color frames and compressed NumPy files store synthetic depth. A bounded queue keeps simulation recording off the frame-processing path and counts dropped frames. Camera sessions store color data and open in dataset review. The built-in replay and dark-contour baseline tools use simulation recordings. [Session store](src/balloontrack/recording.py)

To replay a simulation session, stop the simulator and use the same data directory as the recording. The replay starts paused. Open **Sessions** to use its transport controls.

```bash
.venv/bin/python -m balloontrack.cli replay SESSION_ID
```

## Camera-only observation

Copy the example configuration, set `camera_device` to a local device path or index, and run the camera profile from the repository root. The optional console prints the selected track and its image-space offset. [Camera configuration](config/camera.example.json)

```bash
cp config/camera.example.json config/camera.local.json
.venv/bin/python -m balloontrack.cli camera --config config/camera.local.json --console
```

The Pi deployment log records Logitech C270 capture through V4L2 at 640 × 480 and 15 fps, and a later run with the opt-in red-contour demo. The observation profile provides RGB preview, a recording page at `/recordings`, and camera-health diagnostics. Balloon-class inference requires separately supplied ONNX weights and metadata declaring the balloon class, model format, source, and license. The project has no reported held-out real-camera accuracy or metric range. [Deployment log](docs/deployment.md) · [Model contract and recording workflow](docs/camera-only.md)

## CAD and assembly

- Browse the extracted 6 mm prototype files, including STEP models, printable STLs, laser-cut files, and CadQuery source. [Sender Rev A CAD files](hardware/BalloonTrack_Sender_RevA/) · [Complete ZIP](hardware/BalloonTrack_Sender_RevA_Complete_Package.zip)
- Guide C.1 covers the 8 mm Rev C build with a Raspberry Pi and Logitech C270. It lists the separate Rev C cut files and printed parts for that build. [Assembly guide (PDF)](hardware/BalloonTrack_Assembly_Guide_8mm_Pi_Only.pdf)

## Verification

```bash
make test
make lint
make build
```

The post-merge verification passed 50 Python tests, 8 dashboard unit tests, the shared firmware protocol vectors, lint checks, and the production build. A live Chromium check verified navigation between the two views, advancing video and tracking telemetry, the mobile layout, and recovery after a status connection interruption. The earlier research-dashboard run exercised recording, review, annotation, comparison, CSV export, replay playback, and seeking. Its smoke-test recording contained 30 frames with zero source gaps and zero writer drops.

Useful API entry points include `/docs` for interactive API documentation, `/api/status` for mode and diagnostics, `/api/sessions/{id}/timeline` for recording integrity, `/api/sessions/{id}/export.csv` for exports, and `/api/experiments/compare?session_id={id}` for the future-label comparison. [API routes](src/balloontrack/api.py)

## Repository map

| Location | Contents |
| --- | --- |
| [`src/balloontrack/`](src/balloontrack/) | FastAPI host, perception, tracking, simulation, calibration, recording, replay, and evaluation |
| [`dashboard/`](dashboard/) | React/TypeScript dashboard, camera recording page, and browser tests |
| [`turret/`](turret/) | Merged Pi console source and the shared dark layout used by the local simulation view |
| [`config/`](config/) and [`tools/`](tools/) | Profile examples, offline threshold search, and checkerboard calibration |
| [`tests/`](tests/) and [`firmware/`](firmware/) | Host tests, shared protocol vectors, and output-free ESP32-S3 scaffold |
| [`hardware/`](hardware/) | Extracted Sender Rev A CAD files, assembly viewer, ZIP download, and 8 mm Raspberry Pi assembly guide |
| [`docs/`](docs/), [`PLANS.md`](PLANS.md), and [`AI_USE.md`](AI_USE.md) | Deployment, implementation and validation history, assumptions, and contribution provenance |

Pull request #1 merged the Pi console from `ananya_branch` into `main`. Its tracking path consumes image-space coordinates from the camera service, with measured and Kalman-predicted positions available. The benchmark in this README measures the seeded software simulator. [Merge history](https://github.com/zoraizmohammad/BalloonTrack/pull/1)
