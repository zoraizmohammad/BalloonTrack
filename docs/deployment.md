# Deployment notes

The simulator and explicit camera-only observation profile both bind to loopback. The user's supplied Pi hostname is `balloon` and SSH user is `balloon`. This coding environment has not resolved `balloon.local` or connected to the Pi, so its OS, architecture, RAM, Python version, camera device, and measured throughput remain unknown. No Pi installation or service setup has been performed.

## Camera-only release on the Pi

First establish an authorized SSH connection without disabling host-key checking. The laptop and Pi must have a reachable network path. On this Windows machine, `balloon.local` did not resolve from DukeOpen or DukeVisitor on 2026-11-21; do not guess an IP or connect to an unrelated advertised SSH device.

```powershell
ssh balloon@balloon.local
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
scp "$releaseBundlePath" balloon@balloon.local:~/balloontrack-camera.bundle
```

On the reachable Pi, preserve any existing deployment, then clone the bundle into a new release directory:

```sh
mkdir -p ~/balloontrack/releases
git clone ~/balloontrack-camera.bundle ~/balloontrack/releases/<commit>
```

Use the short commit printed by `git rev-parse --short HEAD` in place of `<commit>`. From Windows, copy the already built frontend into the cloned release's `dashboard/` directory:

```powershell
scp -r .\dashboard\dist balloon@balloon.local:~/balloontrack/releases/<commit>/dashboard/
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

Verify `/api/status` locally on the Pi, the live color preview, negotiated mode, receipt/result ages, camera disconnect/recovery, and `MODEL_MISSING` or a reviewed balloon model before considering any service. Stop the manual process with Ctrl+C. Rollback is to stop this process and restart the preserved previous release using **its own** configuration and documented entry point. No service file or automatic startup is installed by this patch. For a laptop browser, once SSH works, use `ssh -L 8000:127.0.0.1:8000 balloon@balloon.local`, then open <http://127.0.0.1:8000> on the laptop. This is an unauthenticated local API; do not bind it to the campus LAN.

## Existing simulation deployment

1. Inspect the target OS, architecture, Python version, RAM and existing packages first. If compatible, use Python 3.11 through 3.13 and the pinned lockfile; confirm wheels for the actual ARM platform. Node.js is needed only when building dashboard assets on the Pi.
2. Run `make setup` on the target, or build `dashboard/dist` on a development machine and copy the reviewed assets alongside the host package. `make demo` runs only the simulator.
3. Keep the HTTP service on `127.0.0.1:8000`. For a remote browser, use an SSH tunnel with the actual account and reachable hostname, such as `ssh -L 8000:127.0.0.1:8000 balloon@balloon.local`, and open `http://127.0.0.1:8000`. Do not expose this unauthenticated API to a LAN or the internet.
4. Keep `data/` on a writable volume with adequate free space. It is ignored by Git. Recording is limited to 9000 frames per session; the in-memory writer queue holds at most eight pending frames and drops on overload. Back up or delete old sessions manually after review. Logs and media are not automatically rotated beyond that per-session limit.
5. Do not run multiple host processes against the same devices or data directory. The current simulator does not own physical devices; hardware mode remains blocked. A future real deployment needs a process lock, authenticated control session, fixed device identities, measured performance, and a separately reviewed system service that starts disarmed.

The ESP-IDF build validates source compilation only. It is not a flashing instruction or hardware acceptance test. Follow [hardware-validation.md](hardware-validation.md) before considering unloaded physical integration.
