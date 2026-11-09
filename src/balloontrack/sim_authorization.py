from __future__ import annotations


class SimulatedAuthorization:
    def __init__(self, button_pressed_at_start: bool = False) -> None:
        self.state = "TRACK_ONLY"
        self.button_pressed = button_pressed_at_start
        self.released_since_connect = not button_pressed_at_start
        self.simulated_actions = 0

    def update_readiness(self, target_fresh: bool, synthetic_depth_valid: bool) -> None:
        if self.state in ("FAULT", "DISARMED"):
            return
        if self.state == "SHOT_ACTIVE":
            self.state = "WAIT_RELEASE"
            return
        if self.state == "WAIT_RELEASE":
            if not self.button_pressed:
                self.state = "DISARMED"
            return
        ready = target_fresh and synthetic_depth_valid
        if self.state == "READY" and not ready:
            self.state = "TRACK_ONLY"
        elif self.state == "TRACK_ONLY" and ready and not self.button_pressed:
            self.state = "READY"

    def set_button(self, pressed: bool) -> bool:
        press_edge = pressed and not self.button_pressed
        self.button_pressed = pressed
        if not pressed:
            self.released_since_connect = True
            if self.state == "WAIT_RELEASE":
                self.state = "DISARMED"
        if self.state == "READY" and press_edge and self.released_since_connect:
            self.state = "SHOT_ACTIVE"
            self.simulated_actions += 1
            return True
        return False

    def stop(self) -> None:
        if self.state != "FAULT":
            self.state = "DISARMED"

    def rearm_tracking(self) -> bool:
        if self.state != "DISARMED" or self.button_pressed:
            return False
        self.state = "TRACK_ONLY"
        return True

    def fault(self) -> None:
        self.state = "FAULT"

    def clear_fault(self) -> bool:
        if self.state != "FAULT" or self.button_pressed:
            return False
        self.state = "DISARMED"
        return True
