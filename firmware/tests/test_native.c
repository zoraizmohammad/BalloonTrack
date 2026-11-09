#include "protocol.h"
#include "safety.h"

#include <assert.h>
#include <stdint.h>
#include <string.h>

static void test_protocol(void) {
    const uint8_t hello[] = {
        0xb7, 0x54, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0xc0, 0x55, 0xfe, 0x21
    };
    bt_frame frame = {.type = BT_HELLO};
    uint8_t encoded[BT_MAX_FRAME];
    size_t written = 0;
    assert(bt_encode(&frame, encoded, sizeof(encoded), &written));
    assert(written == sizeof(hello));
    assert(memcmp(encoded, hello, sizeof(hello)) == 0);
    assert(bt_decode_one(hello, sizeof(hello), &frame));
    encoded[5] = 0xff;
    assert(!bt_decode_one(encoded, written, &frame));

    bt_decoder decoder = {0};
    assert(!bt_decoder_push(&decoder, 0x61, &frame));
    for (size_t i = 0; i < sizeof(hello) - 1; ++i)
        assert(!bt_decoder_push(&decoder, hello[i], &frame));
    assert(bt_decoder_push(&decoder, hello[sizeof(hello) - 1], &frame));
    assert(frame.type == BT_HELLO && decoder.rejected == 1);
}

static void test_freshness_and_limits(void) {
    bt_safety safety;
    bt_safety_init(&safety, false);
    bt_safety_connect(&safety, 42, false);
    assert(!bt_safety_heartbeat(&safety, 41, 1, 1000));
    assert(bt_safety_heartbeat(&safety, 42, 1, 1000));
    assert(!bt_safety_heartbeat(&safety, 42, 1, 1001));
    uint8_t digest[32] = {1};
    uint8_t wrong_digest[32] = {2};
    assert(!bt_safety_set_digest(&safety, 42, 2, wrong_digest, digest));
    assert(bt_safety_set_digest(&safety, 42, 3, digest, digest));
    assert(bt_safety_mode(&safety, 42, 4, BT_TRACK_ONLY, false, 1002));
    uint32_t lease_id = 0;
    assert(bt_safety_lease(&safety, 42, 5, 1003, &lease_id));
    bt_motion_limits limits = {-45000, 45000, -15000, 15000, true};
    assert(!bt_safety_motion(&safety, 42, 6, lease_id, 46000, 0, 1, &limits, 1004));
    assert(!bt_safety_motion(&safety, 42, 7, lease_id, 0, 0, 1, &limits, 1103));
    assert(bt_safety_lease(&safety, 42, 8, 1104, &lease_id));
    assert(!bt_safety_motion(&safety, 42, 9, lease_id, 0, 0, 101, &limits, 1105));
    assert(bt_safety_motion(&safety, 42, 10, lease_id, 0, 0, 20, &limits, 1106));
    assert(!bt_safety_motion(&safety, 42, 11, lease_id, 0, 0, 20, &limits, 1107));
    assert(!bt_safety_request_ready(&safety, true, false, 1108));
    bt_safety_tick(&safety, false, false, false, 1300);
    assert(safety.state == BT_DISARMED && !safety.pending_motion);
}

static void test_authorization(void) {
    bt_safety safety;
    bt_safety_connect(&safety, 19, true);
    safety.state = BT_TRACK_ONLY;
    safety.link_deadline_ms = 1000;
    safety.target_deadline_ms = 1000;
    assert(!bt_safety_request_ready(&safety, true, true, 10));
    assert(!bt_safety_tick(&safety, true, true, true, 11));
    assert(!bt_safety_tick(&safety, false, true, true, 12));
    assert(bt_safety_request_ready(&safety, true, true, 13));
    assert(bt_safety_tick(&safety, true, true, true, 14));
    assert(safety.state == BT_SHOT_ACTIVE);
    assert(!bt_safety_tick(&safety, true, true, true, 15));
    assert(safety.state == BT_WAIT_RELEASE);
    assert(!bt_safety_tick(&safety, true, true, true, 16));
    assert(!bt_safety_tick(&safety, false, true, true, 17));
    assert(safety.state == BT_DISARMED);
    bt_safety_fault(&safety);
    bt_safety_stop(&safety);
    assert(safety.state == BT_FAULT_STATE);
    assert(!bt_safety_request_ready(&safety, true, true, 18));
    assert(!bt_safety_clear_fault(&safety, true));
    assert(bt_safety_clear_fault(&safety, false));
    bt_safety_stop(&safety);
    bt_safety_stop(&safety);
    assert(safety.state == BT_DISARMED);
}

int main(void) {
    test_protocol();
    test_freshness_and_limits();
    test_authorization();
    return 0;
}
