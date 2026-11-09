#ifndef BALLOONTRACK_SAFETY_H
#define BALLOONTRACK_SAFETY_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    BT_DISARMED = 0,
    BT_TRACK_ONLY = 1,
    BT_MANUAL_UNLOADED = 2,
    BT_READY = 3,
    BT_SHOT_ACTIVE = 4,
    BT_WAIT_RELEASE = 5,
    BT_FAULT_STATE = 6
} bt_state;

typedef struct {
    int32_t yaw_min_mdeg;
    int32_t yaw_max_mdeg;
    int32_t pitch_min_mdeg;
    int32_t pitch_max_mdeg;
    bool reviewed;
} bt_motion_limits;

typedef struct {
    bt_state state;
    uint32_t session;
    uint32_t last_sequence;
    uint32_t lease_id;
    uint32_t next_lease_id;
    uint64_t link_deadline_ms;
    uint64_t lease_deadline_ms;
    uint64_t target_deadline_ms;
    bool button_was_pressed;
    bool button_released_after_connect;
    bool digest_matches_profile;
    bool pending_motion;
    int32_t yaw_mdeg;
    int32_t pitch_mdeg;
} bt_safety;

void bt_safety_init(bt_safety *safety, bool button_pressed);
void bt_safety_connect(bt_safety *safety, uint32_t new_session, bool button_pressed);
void bt_safety_stop(bt_safety *safety);
void bt_safety_fault(bt_safety *safety);
bool bt_safety_clear_fault(bt_safety *safety, bool button_pressed);
bool bt_safety_heartbeat(bt_safety *safety, uint32_t session, uint32_t sequence, uint64_t now_ms);
bool bt_safety_set_digest(bt_safety *safety, uint32_t session, uint32_t sequence,
                          const uint8_t digest[32], const uint8_t reviewed_digest[32]);
bool bt_safety_mode(bt_safety *safety, uint32_t session, uint32_t sequence,
                    bt_state mode, bool unloaded_reviewed, uint64_t now_ms);
bool bt_safety_lease(bt_safety *safety, uint32_t session, uint32_t sequence,
                     uint64_t now_ms, uint32_t *lease_id);
bool bt_safety_motion(bt_safety *safety, uint32_t session, uint32_t sequence,
                      uint32_t lease_id, int32_t yaw_mdeg, int32_t pitch_mdeg,
                      uint16_t target_age_ms, const bt_motion_limits *limits, uint64_t now_ms);
bool bt_safety_request_ready(bt_safety *safety, bool prerequisites_ready,
                             bool toy_output_enabled, uint64_t now_ms);
bool bt_safety_tick(bt_safety *safety, bool button_pressed, bool prerequisites_ready,
                    bool toy_output_enabled, uint64_t now_ms);

#endif
