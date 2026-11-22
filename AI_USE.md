# AI assistance and provenance

This implementation was produced with Codex assistance under Mohammad Zoraiz's direction on 2026-11-08. Codex wrote and reviewed host, dashboard, firmware scaffold, tests, and documentation. The repository commit identity records the person who authorized the work, not a claim of unaided authorship. The classroom project is by Sulaiman Khydyr uulu, Ananya Agrawal, and Mohammad Zoraiz.

The runtime uses third-party packages listed in `pyproject.toml` and `dashboard/package-lock.json`. No third-party firmware or model weights are copied into this repository. Hardware protocol notes cite original vendor documentation in `docs/sources.md`. No device measurements or physical trials were performed by Codex.

On 2026-11-21, Codex also implemented the camera-only observation mode, UVC capture/reconnect handoff, ONNX model contract, visual ID tracking, dashboard changes, tests, and deployment/evaluation documentation under Mohammad Zoraiz's direction. The provided fabrication package and its audit were read but not modified. No balloon weights were supplied or generated, and no physical Pi, webcam, actuator, or projectile system was accessed or tested. Local synthetic and mocked tests establish software behavior only.

The supplied Sender Rev A fabrication archive was subsequently added to Git unchanged at the user's request to push all non-instruction changes. Its own source and provenance files retain their original notices and AI-assistance statement. Adding it to this repository does not validate the mechanical fit or update its historical electronics descriptions.

Codex later checked the Pi camera release through its read-only status endpoint and added host receipt-to-preview timing in the separate development checkout. Validation used the existing native C tests and Python tests with a fake capture source for the new diagnostic. The live release was left running.

Pi-side Codex work also added an opt-in red-contour demonstration and typed camera recording controls. Its development log records detached servo bench tests; this Windows integration did not repeat those physical tests or enable motor output in the camera application. The instruction files brought to the Pi for Codex context remain outside the published repository.

On 2026-11-22, Codex added optional camera status reporting to the host terminal using the existing red-contour demo and visual tracker. Synthetic software tests checked measured, predicted, and stale image-coordinate output. This change did not read GPIO, switch a relay, open the servo adapter, move hardware, or validate balloon recognition.
