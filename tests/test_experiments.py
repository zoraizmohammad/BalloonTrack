from pathlib import Path
import time

from balloontrack.config import DetectorConfig
from balloontrack.experiments import compare_image_space_baselines
from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedScene


def test_matched_recording_baselines_use_manual_labels(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    session = store.start("simulation")
    scene = SimulatedScene()
    for frame_id in range(1, 5):
        frame = scene.frame(frame_id, frame_id / 15)
        store.append(frame, time.monotonic_ns(), None)
        x, y = frame.true_center_px
        store.set_label(session["id"], frame_id, True, (x - 40, y - 48, 80, 96))
    store.stop()
    report = compare_image_space_baselines(store, session["id"], DetectorConfig())
    assert report["labeled_visible_frames"] == 4
    assert report["latest"]["count"] == 2
    assert report["filtered"]["count"] == 2
    assert report["predicted"]["count"] == 2
    assert report["prediction_horizon_ms"] == 120
    assert "no physical outcome" in report["source"]
