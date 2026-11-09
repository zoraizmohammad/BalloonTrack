# BalloonTrack execution plan

## Repository review on 2026-11-08

- `README.md` was the only tracked file. `AGENTS.md`, the build brief, and `START_HERE.md` are untracked instructions and will not be staged.
- No dependencies, firmware, hardware profile, or tests existed before this work.
- The available Python 3.11.9 installation was outside the initial sandbox; it is now accessible. The PATH `python` points to a broken bundled Python 3.8.7, so commands below use the explicit 3.11 path.
- No physical device, measured calibration, servo variant, pin map, or controller toolchain has been verified.

## Slices

- [x] Simulation, OpenCV detector/tracker, FastAPI telemetry, and connected dashboard implementation.
- [ ] Bounded recording, isolated replay, and offline evaluation.
- [ ] Camera source and blocked SEN0581 adapter until packet metadata and units are verified.
- [ ] Validated calibration profile storage and geometry gates.
- [ ] Controller link codec, simulator, and output-free firmware safety core.
- [ ] Dataset review, offline tuning, deployment docs, and integration tests.

## Evidence and next step

The initial repository checks found no preexisting implementation to preserve. `python -m pytest -q` passed 4 tests after the first simulation/API slice. The dashboard agent reported `npm.cmd run build`, `npm.cmd run lint`, and `npm.cmd test` passing 5 tests; browser integration is still in progress. Next, exercise the running dashboard against the live API, then add profile validation and protocol fixtures. Hardware checks remain manual and unloaded; see `docs/hardware-validation.md`.
