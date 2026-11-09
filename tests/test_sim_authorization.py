from balloontrack.sim_authorization import SimulatedAuthorization


def test_held_button_is_not_queued_and_one_action_requires_release() -> None:
    controller = SimulatedAuthorization(button_pressed_at_start=True)
    controller.update_readiness(True, True)
    assert controller.state == "TRACK_ONLY"
    assert not controller.set_button(True)
    controller.set_button(False)
    controller.update_readiness(True, True)
    assert controller.state == "READY"
    assert controller.set_button(True)
    assert controller.simulated_actions == 1
    controller.update_readiness(True, True)
    assert controller.state == "WAIT_RELEASE"
    assert not controller.set_button(True)
    controller.set_button(False)
    assert controller.state == "DISARMED"
    assert controller.simulated_actions == 1
    assert controller.rearm_tracking()
    controller.update_readiness(True, True)
    assert controller.set_button(True)
    assert controller.simulated_actions == 2


def test_fault_latches_and_stop_is_idempotent() -> None:
    controller = SimulatedAuthorization()
    controller.update_readiness(True, True)
    controller.fault()
    controller.stop()
    controller.stop()
    assert controller.state == "FAULT"
    controller.set_button(True)
    assert not controller.clear_fault()
    controller.set_button(False)
    assert controller.clear_fault()
    assert controller.state == "DISARMED"
