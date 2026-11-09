from pathlib import Path
import time

import pytest

from balloontrack.config import DetectorConfig
from balloontrack.recording import SessionStore
from balloontrack.simulation import SimulatedScene
from balloontrack.tuning import tune_thresholds


def labeled_session(store: SessionStore, frame_id: int) -> str:
    session = store.start("simulation")
    scene = SimulatedScene()
    positive = scene.frame(frame_id, frame_id / 15)
    store.append(positive, time.monotonic_ns(), None)
    x, y = positive.true_center_px
    store.set_label(session["id"], frame_id, True, (x - 40, y - 48, 80, 96))
    negative = scene.frame(frame_id + 1, frame_id / 15 + 0.1)
    negative.color_bgr[:] = 185
    store.append(negative, time.monotonic_ns(), None)
    store.set_label(session["id"], frame_id + 1, False, None)
    store.stop()
    return session["id"]


def test_session_grouped_tuning(tmp_path: Path) -> None:
    store = SessionStore(tmp_path)
    training = labeled_session(store, 1)
    heldout = labeled_session(store, 20)
    report = tune_thresholds(store, [training], [heldout], [50, 70, 100], DetectorConfig())
    assert report["train"]["detection_recall"] == 1
    assert report["heldout"]["detection_recall"] == 1
    assert report["train_session_ids"] != report["heldout_session_ids"]
    with pytest.raises(ValueError, match="disjoint"):
        tune_thresholds(store, [training], [training], [70], DetectorConfig())
