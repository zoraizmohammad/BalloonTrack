#include "safety.h"

#include <string.h>

static bool current_sequence(bt_safety *safety, uint32_t session, uint32_t sequence) {
    if (session == 0 || session != safety->session || sequence <= safety->last_sequence)
        return false;
    safety->last_sequence = sequence;
    return true;
}

static bool link_fresh(const bt_safety *safety, uint64_t now_ms) {
    return safety->link_deadline_ms != 0 && now_ms < safety->link_deadline_ms;
}

void bt_safety_init(bt_safety *safety, bool button_pressed) {
    memset(safety, 0, sizeof(*safety));
    safety->state = BT_DISARMED;
    safety->button_was_pressed = button_pressed;
    safety->button_released_after_connect = !button_pressed;
}

void bt_safety_connect(bt_safety *safety, uint32_t new_session, bool button_pressed) {
    bt_safety_init(safety, button_pressed);
    safety->session = new_session;
}

void bt_safety_stop(bt_safety *safety) {
    if (safety->state != BT_FAULT_STATE) safety->state = BT_DISARMED;
    safety->pending_motion = false;
    safety->lease_id = 0;
    safety->lease_deadline_ms = 0;
    safety->target_deadline_ms = 0;
}

void bt_safety_fault(bt_safety *safety) {
    bt_safety_stop(safety);
    safety->state = BT_FAULT_STATE;
}

bool bt_safety_clear_fault(bt_safety *safety, bool button_pressed) {
    if (safety->state != BT_FAULT_STATE || button_pressed) return false;
    safety->state = BT_DISARMED;
    bt_safety_stop(safety);
    safety->button_was_pressed = false;
    safety->button_released_after_connect = true;
    return true;
}

bool bt_safety_heartbeat(bt_safety *safety, uint32_t session, uint32_t sequence, uint64_t now_ms) {
    if (safety->state == BT_FAULT_STATE || !current_sequence(safety, session, sequence))
        return false;
    safety->link_deadline_ms = now_ms + 300;
    return true;
}

bool bt_safety_set_digest(bt_safety *safety, uint32_t session, uint32_t sequence,
                          const uint8_t digest[32], const uint8_t reviewed_digest[32]) {
    if (!digest || !reviewed_digest || safety->state == BT_FAULT_STATE ||
        !current_sequence(safety, session, sequence)) return false;
    bt_safety_stop(safety);
    bool nonzero = false;
    for (size_t i = 0; i < 32; ++i) nonzero |= reviewed_digest[i] != 0;
    safety->digest_matches_profile = nonzero && memcmp(digest, reviewed_digest, 32) == 0;
    return safety->digest_matches_profile;
}

bool bt_safety_mode(bt_safety *safety, uint32_t session, uint32_t sequence,
                    bt_state mode, bool unloaded_reviewed, uint64_t now_ms) {
    if (!current_sequence(safety, session, sequence) || safety->state == BT_FAULT_STATE)
        return false;
    if (mode == BT_DISARMED) {
        bt_safety_stop(safety);
        return true;
    }
    if ((mode != BT_TRACK_ONLY && mode != BT_MANUAL_UNLOADED) ||
        !link_fresh(safety, now_ms) || !safety->digest_matches_profile ||
        (mode == BT_MANUAL_UNLOADED && !unloaded_reviewed)) return false;
    bt_safety_stop(safety);
    safety->state = mode;
    return true;
}

bool bt_safety_lease(bt_safety *safety, uint32_t session, uint32_t sequence,
                     uint64_t now_ms, uint32_t *lease_id) {
    if (!current_sequence(safety, session, sequence) || !link_fresh(safety, now_ms) ||
        !lease_id || safety->state != BT_TRACK_ONLY) return false;
    ++safety->next_lease_id;
    if (safety->next_lease_id == 0) ++safety->next_lease_id;
    safety->lease_id = safety->next_lease_id;
    safety->lease_deadline_ms = now_ms + 100;
    *lease_id = safety->lease_id;
    return true;
}

bool bt_safety_motion(bt_safety *safety, uint32_t session, uint32_t sequence,
                      uint32_t lease_id, int32_t yaw_mdeg, int32_t pitch_mdeg,
                      uint16_t target_age_ms, const bt_motion_limits *limits, uint64_t now_ms) {
    if (!current_sequence(safety, session, sequence) || safety->state != BT_TRACK_ONLY ||
        !link_fresh(safety, now_ms) || lease_id == 0 || lease_id != safety->lease_id ||
        now_ms >= safety->lease_deadline_ms || target_age_ms > 100 || !limits ||
        !limits->reviewed || limits->yaw_min_mdeg >= limits->yaw_max_mdeg ||
        limits->pitch_min_mdeg >= limits->pitch_max_mdeg ||
        yaw_mdeg < limits->yaw_min_mdeg || yaw_mdeg > limits->yaw_max_mdeg ||
        pitch_mdeg < limits->pitch_min_mdeg || pitch_mdeg > limits->pitch_max_mdeg)
        return false;
    safety->yaw_mdeg = yaw_mdeg;
    safety->pitch_mdeg = pitch_mdeg;
    safety->pending_motion = true;
    safety->target_deadline_ms = now_ms + 100;
    safety->lease_id = 0;
    return true;
}

bool bt_safety_request_ready(bt_safety *safety, bool prerequisites_ready,
                             bool toy_output_enabled, uint64_t now_ms) {
    if (safety->state != BT_TRACK_ONLY || !prerequisites_ready || !toy_output_enabled ||
        !link_fresh(safety, now_ms) || now_ms >= safety->target_deadline_ms ||
        !safety->button_released_after_connect || safety->button_was_pressed)
        return false;
    safety->state = BT_READY;
    return true;
}

bool bt_safety_tick(bt_safety *safety, bool button_pressed, bool prerequisites_ready,
                    bool toy_output_enabled, uint64_t now_ms) {
    bool press_edge = button_pressed && !safety->button_was_pressed;
    safety->button_was_pressed = button_pressed;
    if (!button_pressed) safety->button_released_after_connect = true;
    if (safety->state == BT_FAULT_STATE || safety->state == BT_DISARMED) return false;
    if (!link_fresh(safety, now_ms) ||
        ((safety->state == BT_TRACK_ONLY || safety->state == BT_READY ||
          safety->state == BT_SHOT_ACTIVE) &&
         safety->target_deadline_ms != 0 && now_ms >= safety->target_deadline_ms)) {
        bt_safety_stop(safety);
        return false;
    }
    if ((safety->state == BT_READY || safety->state == BT_SHOT_ACTIVE) &&
        (!prerequisites_ready || !toy_output_enabled)) {
        bt_safety_stop(safety);
        return false;
    }
    if (safety->state == BT_SHOT_ACTIVE) {
        safety->state = BT_WAIT_RELEASE;
        return false;
    }
    if (safety->state == BT_WAIT_RELEASE) {
        if (!button_pressed) safety->state = BT_DISARMED;
        return false;
    }
    if (safety->state == BT_READY) {
        if (press_edge && safety->button_released_after_connect) {
            safety->state = BT_SHOT_ACTIVE;
            return true;
        }
    }
    return false;
}
