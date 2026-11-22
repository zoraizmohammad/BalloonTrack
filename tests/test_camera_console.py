from balloontrack.camera_console import format_camera_status


def test_console_marks_measured_and_predicted_image_offsets() -> None:
    status = {
        "frame_id": 7,
        "camera": {"health": "OK", "frame_width_px": 320, "frame_height_px": 240},
        "detector": {"health": "RED_CONTOUR_DEMO"},
        "visual_state": "TRACKING",
        "target": {
            "detected": True,
            "track_id": 2,
            "x_px": 220.0,
            "y_px": 80.0,
            "predicted_x_px": 225.0,
            "predicted_y_px": 75.0,
        },
    }
    measured = format_camera_status(status)
    assert "detector=RED_CONTOUR_DEMO" in measured
    assert "track=2 measured_px=(220.0,80.0) image_offset_px=(+60.0,-40.0)" in measured

    status["visual_state"] = "PREDICTED"
    status["target"]["detected"] = False
    predicted = format_camera_status(status)
    assert "predicted_px=(225.0,75.0)" in predicted
    assert "measured_px" not in predicted

    status["camera"]["health"] = "STALE"
    status["visual_state"] = "STALE"
    stale = format_camera_status(status)
    assert "image_offset_px" not in stale
    assert "measured_px" not in stale
    assert "predicted_px" not in stale
