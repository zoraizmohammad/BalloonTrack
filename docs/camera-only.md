# Camera-only observation profile

`balloontrack camera` is a separate host profile. It opens one RGB UVC camera, keeps the newest received frame, runs an optional balloon model, tracks image-space detections, and serves the existing API and dashboard. It never creates the in-memory controller link, opens an MCU/serial port, starts a depth source, or writes GPIO. Simulation and replay remain separate modes. The default CLI mode remains the simulator.

## Configure and run

Use `config/camera.example.json` as the schema example. Copy it to ignored `config/camera.local.json` and edit that local copy. `camera_device` accepts a full device path or a JSON integer index. On Linux, `auto` first checks `/dev/v4l/by-id/*-video-index0`, then `/dev/video*`, and refuses to guess if more than one candidate exists. Check `ls -l /dev/v4l/by-id/` and `v4l2-ctl --list-devices` on the actual Pi. The connected Logitech C270 was observed at `/dev/v4l/by-id/usb-046d_C270_HD_WEBCAM_E080DDD0-video-index0` with a 640x480, 15 fps mode on 2026-11-21; its real-world recognition performance remains unmeasured.

`width_px`, `height_px`, and `frame_rate_hz` are requests, not guarantees. `camera_properties` may contain only `exposure`, `auto_exposure`, `brightness`, `contrast`, `saturation`, `gain`, `focus`, or `autofocus`, with finite numeric values. The API reports set results and backend readback; neither establishes sensor exposure time or capture latency. The `freshness_ms` limit covers host receipt and processing ages, not photon-to-display latency. The frame timestamp is host monotonic **receipt** time. No exposure timestamp is claimed.

```sh
cp config/camera.example.json config/camera.local.json
# Edit camera_device after listing actual devices.
.venv/bin/python -m balloontrack.cli camera --config config/camera.local.json
```

Add `--console` to print status changes and at most one advancing frame per second in the terminal. A selected track reports its ID, measured or predicted pixel center, and image offset from the frame center. Positive horizontal offset means image right; positive vertical offset means image down. These values are observations, not calibrated yaw/pitch angles or actuator requests. The console option does not open GPIO or serial devices.

The service binds to `127.0.0.1:8000`. The annotated MJPEG preview uses the same frame as its measured boxes and track markers and prints its sequence number. The separately polled JSON status may be newer than the image currently being painted; the browser never draws status boxes over a different frame. When the camera fails or the status transport stalls, the UI hides the old preview/lock. Camera reopen retries after `camera_reopen_s` seconds. The capture handoff has one frame slot; overwritten-frame count measures frames replaced before inference, not all sensor or driver buffering.

In `GET /api/status`, `receipt_to_preview_ms` measures the interval from host receipt of the reported `frame_id` through completion of its annotated JPEG. It includes the wait before processing and the time spent processing the frame. It is null until the first preview completes and can retain the last measurement when capture is stale. Use it with camera health and `result_age_ms`, the age of that preview at the status sample. Camera exposure, network transfer, and browser rendering lie outside this interval.

## Recognition and tracking

Set `"red_contour_demo": true` in the local camera configuration for a controlled red-object demo with both model paths unset. It defaults to `false`. The detector uses OpenCV HSV and rounded contours and feeds the existing Kalman tracker. The preview and detector status identify the demo. Other rounded red objects may be detected; these proposals are not validated balloon recognition.

No balloon-trained weights are present. With both model paths `null`, preview, recording, and diagnostics work, while the detector reports `MODEL_MISSING`. A generic COCO model is rejected by the required class mapping; sports ball and kite are not balloon labels. Do not use the simulator's dark-contour output as recognition evidence for camera footage.

The supported integration contract is an Ultralytics YOLOv8/YOLO11 detection ONNX export with no graph NMS and one output of shape `(1, 4 + class_count, proposals)` or its transpose. Coordinates are input-image pixel `xywh` and per-class scores follow. The adapter letterboxes BGR camera frames to RGB float input scaled to 0–1, decodes the **balloon** class, maps clipped boxes through the crop/letterbox to original pixels, and performs overlap suppression. Verify the actual export shape against the model before use. A metadata file alongside the externally supplied ONNX file must contain, for example:

```json
{
  "format": "yolov8_onnx_xywh",
  "input_size_px": 640,
  "class_names": ["balloon"],
  "license": "The reviewed license identifier for these weights",
  "source": "The reviewed training/export source for these weights"
}
```

Set both `model_path` and `model_metadata_path` in the local camera configuration. The runtime records the weights SHA-256, declared class mapping, input size, backend, source, and license in detector status. The metadata declarations require human provenance review; the software cannot certify the truth of a license string. Missing/invalid files show `MODEL_ERROR` and leave camera preview available. No weight download URL, accuracy result, or model license has been assumed.

Relative model and data paths are resolved from the process working directory, not from the configuration file's directory. Use absolute paths in a Pi deployment if the config lives outside the release folder.

Tuning revisions use the existing SQLite config store. Camera controls validate `score_threshold`, `min_visual_size_px`, normalized `roi` (`x, y, width, height`), and `track_expiry_ms`. The dashboard's reset button stages documented defaults of 0.5, 12 px, full image, and 500 ms; Apply persists a new revision. Legacy simulation threshold fields remain in the same version-1 config and old revisions load with defaults for the new fields.

OpenCV Kalman filters use measured monotonic elapsed time. Detections receive visual IDs, and the selected ID stays selected while associated observations or bounded predictions support it. After expiry the ID is released; a later selection gets a new ID and `selection_changed` marks the reset. `TRACKING` means a fresh accepted detection, `PREDICTED` means a temporary extrapolation, and `LOST` means the previous selection expired. Camera, detector, and visual states are separate fields. All coordinates are pixels; single-camera intrinsics do not create metric range. The API returns `range_m: null`, `valid: false`, and `source: unavailable` for camera mode.

Camera recordings use the existing sessions database and dataset review UI. New camera sessions use schema version 3: they save JPEGs and measured selected detections, with an empty depth-file sentinel and no depth artifacts. Older simulation/replay sessions retain schema version 2 and their depth files. The simulation detector comparison and legacy replay path are explicitly unavailable for camera-only recordings; this prevents a black-contour detector from being presented as balloon model output. Manual labeling remains useful for model evaluation. The current label schema records at most one reviewed box per frame, so it is insufficient to fully score scenes with multiple balloons without a future label schema change.

## Data and evaluation handoff

Open `/recordings` on the camera dashboard for live preview and two recording presets. Use **Record balloon motion** or **Record empty scene**, then **Stop recording**. The preset is stored with each session in the configured data directory.

Collect actual C270 footage from multiple sessions and locations, with consent and controlled backgrounds. Include different balloon colors, apparent sizes, shapes, backlighting, overcast skies, partial occlusion, and motion blur. Include negative footage with clouds, birds, aircraft, foliage, lamps, and balls. Split whole sessions/locations between training, validation, and held-out evaluation; adjacent video frames must not be randomly distributed across splits. Record camera mode, negotiated resolution/rate, lighting, labels, model hash, and sample counts. On held-out footage report per-condition precision, recall, and false positives with counts. Synthetic circles and mocked ONNX output only verify code geometry and lifecycle behavior. Benchmark actual inference throughput, receipt/result ages, and resource use on the actual Pi before claiming an FPS or field accuracy.

The fixed camera mount limits observation to its visible field of view. This profile performs no automatic mechanical aiming or projectile operation.

The separate `hardware/BalloonTrack_Sender_RevA/` fabrication archive still contains historical BOX-3/SEN0581 electronics metadata in `source/parameters.json`, generated wiring/BOM/assembly text from `source/write_docs.py`, and corresponding reference meshes/routes in `source/build.py`. Its offline viewers are not the live dashboard. None of those generator sources, generated assets, checksums, or 6 mm CAD dimensions was edited or regenerated for this software patch; the later 8 mm assembly discussion is not encoded as a geometry change here.
