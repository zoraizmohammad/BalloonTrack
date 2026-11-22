# Deployment notes

The simulator and explicit camera-only observation profile both bind to loopback. The Pi hostname and SSH user are `balloon`. On 2026-11-22 the Pi was reached at `172.28.3.90` on DukeVisitor; this DHCP address may change. `balloon.local` did not resolve from the Windows laptop. A manual camera-only release is running without a system service.

## Observation console release on 2026-11-22

Commit `3ed1413` was transferred by Git bundle into `/home/balloon/balloontrack/releases/3ed1413` without changing the development checkout or the earlier `e586891` release. Its Python 3.13 virtual environment passed `pip check` and 12 focused tests. The manual process uses `/home/balloon/balloontrack/config/camera.red-demo-3ed1413.json`, copied from the previous red-demo config and set to the observed stable C270 path. The API reported V4L2 capture at 640x480 and 15 fps, `RED_CONTOUR_DEMO`, and an advancing visual track. The log printed measured image offsets. This does not establish that the scene object was a balloon or that any actuator is ready.

The process runs on Pi loopback port 8000. Use the SSH tunnel shown below to open the dashboard from the laptop. On the Pi, inspect it with:

```sh
ps -p "$(cat ~/balloontrack/camera-3ed1413.pid)" -o pid=,args=
curl -fsS http://127.0.0.1:8000/api/status
tail -f ~/balloontrack/logs/camera-3ed1413.log
```

After checking the PID is the BalloonTrack camera process, stop it with `kill "$(cat ~/balloontrack/camera-3ed1413.pid)"`. To start this release again on a free port and camera:

```sh
cd ~/balloontrack/releases/3ed1413
nohup .venv/bin/python -u -m balloontrack.cli camera \
  --config ~/balloontrack/config/camera.red-demo-3ed1413.json \
  --data-dir ~/balloontrack/data --console \
  > ~/balloontrack/logs/camera-3ed1413.log 2>&1 < /dev/null &
echo $! > ~/balloontrack/camera-3ed1413.pid
```

For rollback, stop that process, then start the preserved `e586891` release using the command in the historical section below. Its config, virtual environment, and data remain separate. Neither release opens GPIO or the servo controller in camera mode. The console log grows while the manual process runs; rotate it when restarting if retained long term.

## Observed Pi release on 2026-11-21

The Pi reports Debian 13 (trixie), aarch64, Python 3.13.5, 7.9 GiB RAM, and an attached Logitech C270. Its stable capture path is `/dev/v4l/by-id/usb-046d_C270_HD_WEBCAM_E080DDD0-video-index0`. The deployed Git commit is `e586891` in `/home/balloon/balloontrack/releases/e586891`; its pinned Python dependencies installed in `.venv` and `pip check` passed. The app's API reported V4L2 capture at 640x480 and 15 fps. No model weights are installed, so the detector reports `MODEL_MISSING`. No physical control interfaces are opened.

From a Windows PowerShell connected to the same reachable network, keep this SSH tunnel open and visit <http://127.0.0.1:8000> in a browser:

```powershell
ssh -N -L 8000:127.0.0.1:8000 balloon@172.28.3.90
```

The manual process was started with the following command on the Pi. It writes its PID and log outside the release. If it has stopped, first check that port 8000 and the camera are not already in use before starting another copy:

```sh
cd ~/balloontrack/releases/e586891
mkdir -p ~/balloontrack/logs
nohup .venv/bin/python -m balloontrack.cli camera \
  --config ~/balloontrack/config/camera.local.json \
  --data-dir ~/balloontrack/data \
  > ~/balloontrack/logs/camera-e586891.log 2>&1 < /dev/null &
echo $! > ~/balloontrack/camera.pid
curl -fsS http://127.0.0.1:8000/api/status
```

To inspect or stop the manual process, use:

```sh
ps -p "$(cat ~/balloontrack/camera.pid)" -o pid=,args=
tail -n 50 ~/balloontrack/logs/camera-e586891.log
kill "$(cat ~/balloontrack/camera.pid)"  # only after confirming this PID is BalloonTrack
```

There was no previous BalloonTrack deployment to restore on this Pi. Rollback for this first release is to stop this process; the external config and recordings stay intact. For a later release, keep this directory and restart it using its own `.venv` and the reviewed config. The local SSH tunnel closes with Ctrl+C; stopping the tunnel does not stop the Pi process.

## Camera-only release on the Pi

First establish an authorized SSH connection without disabling host-key checking. The laptop and Pi must have a reachable network path. On this Windows machine, `balloon.local` did not resolve from DukeOpen or DukeVisitor on 2026-11-21. The observed address was `172.28.3.90`; verify the current address on the Pi before reconnecting if DHCP changes it.

```powershell
ssh balloon@172.28.3.90
```

Once connected, inspect the actual host **before choosing package commands**:

```sh
cat /etc/os-release
uname -m
free -h
python3 --version
python3 -m pip --version
command -v git
ls -l /dev/v4l/by-id/ /dev/video* 2>/dev/null
command -v v4l2-ctl && v4l2-ctl --list-devices
python3 -c 'import cv2, numpy; print(cv2.__version__, numpy.__version__)' 2>/dev/null || true
```

Review the output for Python compatibility (`>=3.11,<3.14`), the C270 identity, available capture modes, existing virtual environments, and free space. The repository lockfile was generated on Windows Python 3.11 and **has not been resolved on ARM**. If its wheels are supported on the inspected Pi, create a new release directory and venv, install the pinned lock inside that venv, and run `pip check`. If ARM wheels are unavailable, use Raspberry Pi OS packages such as `python3-opencv` only after checking their installed NumPy/OpenCV versions against this application; `--system-site-packages` can expose apt packages to the venv. Do not use `sudo pip`, `--break-system-packages`, or an OS upgrade as a shortcut. The exact package branch remains pending Pi inspection.

Keep the previous release and data directory intact. A Git bundle carries the reviewed, committed source and the separate historical fabrication archive, but excludes the untracked instruction folder. The camera application does not read the fabrication archive. Build `dashboard/dist` on the development machine and copy it separately because built assets are ignored by Git. From this Windows repository, after checking `git status` and the intended commit:

```powershell
$releaseCommit = (git rev-parse --short HEAD).Trim()
$releaseBundlePath = Join-Path $env:TEMP "balloontrack-camera-$releaseCommit.bundle"
git bundle create "$releaseBundlePath" main
git bundle verify "$releaseBundlePath"
scp "$releaseBundlePath" balloon@172.28.3.90:~/balloontrack-camera.bundle
```

On the reachable Pi, preserve any existing deployment, then clone the bundle into a new release directory:

```sh
mkdir -p ~/balloontrack/releases
git clone -b main ~/balloontrack-camera.bundle ~/balloontrack/releases/<commit>
```

Use the short commit printed by `git rev-parse --short HEAD` in place of `<commit>`. From Windows, copy the already built frontend into the cloned release's `dashboard/` directory:

```powershell
scp -r .\dashboard\dist balloon@172.28.3.90:~/balloontrack/releases/<commit>/dashboard/
```

Keep the camera config and recordings outside the release directory, for example under `~/balloontrack/config/` and `~/balloontrack/data/`, and pass their paths explicitly. After dependencies and a visible camera are checked, start manually:

```sh
mkdir -p ~/balloontrack/config ~/balloontrack/data
cd ~/balloontrack/releases/<commit>
python3 -m venv .venv  # only if the inspected Python and ARM wheels support requirements.lock
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pip check
test -e ~/balloontrack/config/camera.local.json || cp config/camera.example.json ~/balloontrack/config/camera.local.json
# Edit camera_device to the observed /dev/v4l/by-id/...-video-index0 path.
.venv/bin/python -m balloontrack.cli camera --config ~/balloontrack/config/camera.local.json --data-dir ~/balloontrack/data
```

Verify `/api/status` locally on the Pi, the live color preview, negotiated mode, receipt/result ages, camera disconnect/recovery, and `MODEL_MISSING` or a reviewed balloon model before considering any service. Stop a foreground manual process with Ctrl+C. A later release can roll back by stopping its process and restarting the preserved previous release with **its own** configuration and entry point. No service file or automatic startup is installed. For a laptop browser, use `ssh -N -L 8000:127.0.0.1:8000 balloon@172.28.3.90`, then open <http://127.0.0.1:8000> on the laptop. This is an unauthenticated local API; do not bind it to the campus LAN.

## Existing simulation deployment

1. Inspect the target OS, architecture, Python version, RAM and existing packages first. If compatible, use Python 3.11 through 3.13 and the pinned lockfile; confirm wheels for the actual ARM platform. Node.js is needed only when building dashboard assets on the Pi.
2. Run `make setup` on the target, or build `dashboard/dist` on a development machine and copy the reviewed assets alongside the host package. `make demo` runs only the simulator.
3. Keep the HTTP service on `127.0.0.1:8000`. For a remote browser, use an SSH tunnel with the actual account and current address, such as `ssh -N -L 8000:127.0.0.1:8000 balloon@172.28.3.90`, and open `http://127.0.0.1:8000`. Do not expose this unauthenticated API to a LAN or the internet.
4. Keep `data/` on a writable volume with adequate free space. It is ignored by Git. Recording is limited to 9000 frames per session; the in-memory writer queue holds at most eight pending frames and drops on overload. Back up or delete old sessions manually after review. Logs and media are not automatically rotated beyond that per-session limit.
5. Do not run multiple host processes against the same devices or data directory. The current simulator does not own physical devices; hardware mode remains blocked. A future real deployment needs a process lock, authenticated control session, fixed device identities, measured performance, and a separately reviewed system service that starts disarmed.

The ESP-IDF build validates source compilation only. It is not a flashing instruction or hardware acceptance test. Follow [hardware-validation.md](hardware-validation.md) before considering unloaded physical integration.
