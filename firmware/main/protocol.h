#ifndef BALLOONTRACK_PROTOCOL_H
#define BALLOONTRACK_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define BT_VERSION 1u
#define BT_MAX_PAYLOAD 256u
#define BT_FRAME_OVERHEAD 18u
#define BT_MAX_FRAME (BT_FRAME_OVERHEAD + BT_MAX_PAYLOAD)

typedef enum {
    BT_HELLO = 1,
    BT_HELLO_REPLY = 2,
    BT_HEARTBEAT = 3,
    BT_LEASE_REQUEST = 4,
    BT_LEASE_GRANT = 5,
    BT_MOTION = 6,
    BT_STOP = 7,
    BT_ACK = 8,
    BT_TELEMETRY = 9,
    BT_FAULT = 10,
    BT_CONFIG_DIGEST = 11,
    BT_MODE = 12
} bt_message_type;

typedef struct {
    uint8_t type;
    uint16_t length;
    uint32_t session;
    uint32_t sequence;
    uint8_t payload[BT_MAX_PAYLOAD];
} bt_frame;

typedef struct {
    uint8_t buffer[BT_MAX_FRAME];
    size_t used;
    uint32_t rejected;
} bt_decoder;

uint32_t bt_crc32(const uint8_t *bytes, size_t length);
bool bt_encode(const bt_frame *frame, uint8_t *output, size_t capacity, size_t *written);
bool bt_decode_one(const uint8_t *bytes, size_t length, bt_frame *frame);
bool bt_decoder_push(bt_decoder *decoder, uint8_t byte, bt_frame *frame);

#endif
