#!/usr/bin/env bash
# Start the turret console on http://<pi>:8100 (needs the camera service on :8000 for video/tracking).
cd "$(dirname "$0")"
exec .venv/bin/python -u turret.py "$@"
