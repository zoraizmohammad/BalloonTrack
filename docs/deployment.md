# Deployment notes

These steps describe a simulation-only host on a Linux laptop or a 64-bit Raspberry Pi OS installation. The Pi variant, memory, camera modes and measured throughput have not been checked in this project.

1. Install Python 3.11, Node.js, and build tools from trusted platform packages. Confirm wheels for the selected arm64 platform before relying on the pinned lockfile.
2. Run `make setup` on the target, or build `dashboard/dist` on a development machine and copy the reviewed assets alongside the host package. `make demo` runs only the simulator.
3. Keep the HTTP service on `127.0.0.1:8000`. For a remote browser, use an SSH tunnel such as `ssh -L 8000:127.0.0.1:8000 pi@HOST` and open `http://127.0.0.1:8000`. Do not expose this unauthenticated API to a LAN or the internet.
4. Keep `data/` on a writable volume with adequate free space. It is ignored by Git. Recording is limited to 9000 frames per session; the in-memory writer queue holds at most eight pending frames and drops on overload. Back up or delete old sessions manually after review. Logs and media are not automatically rotated beyond that per-session limit.
5. Do not run multiple host processes against the same devices or data directory. The current simulator does not own physical devices; hardware mode remains blocked. A future real deployment needs a process lock, authenticated control session, fixed device identities, measured performance, and a separately reviewed system service that starts disarmed.

The ESP-IDF build validates source compilation only. It is not a flashing instruction or hardware acceptance test. Follow [hardware-validation.md](hardware-validation.md) before considering unloaded physical integration.
