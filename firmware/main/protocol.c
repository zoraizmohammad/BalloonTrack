#include "protocol.h"

#include <string.h>

static uint16_t read_u16(const uint8_t *bytes) {
    return (uint16_t)bytes[0] | (uint16_t)((uint16_t)bytes[1] << 8);
}

static uint32_t read_u32(const uint8_t *bytes) {
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

static void write_u16(uint8_t *bytes, uint16_t value) {
    bytes[0] = (uint8_t)value;
    bytes[1] = (uint8_t)(value >> 8);
}

static void write_u32(uint8_t *bytes, uint32_t value) {
    for (size_t i = 0; i < 4; ++i) bytes[i] = (uint8_t)(value >> (8u * i));
}

static bool valid_length(uint8_t type, uint16_t length) {
    static const uint16_t sizes[] = {0, 0, 12, 0, 0, 6, 14, 0, 2, 5, 2, 32, 1};
    return type >= BT_HELLO && type <= BT_MODE && length == sizes[type];
}

uint32_t bt_crc32(const uint8_t *bytes, size_t length) {
    uint32_t crc = 0xffffffffu;
    for (size_t i = 0; i < length; ++i) {
        crc ^= bytes[i];
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ ((crc & 1u) ? 0xedb88320u : 0u);
    }
    return crc ^ 0xffffffffu;
}

bool bt_encode(const bt_frame *frame, uint8_t *output, size_t capacity, size_t *written) {
    if (!frame || !output || !written || frame->length > BT_MAX_PAYLOAD ||
        !valid_length(frame->type, frame->length) || capacity < BT_FRAME_OVERHEAD + frame->length)
        return false;
    output[0] = 0xb7;
    output[1] = 0x54;
    output[2] = BT_VERSION;
    output[3] = frame->type;
    write_u16(output + 4, frame->length);
    write_u32(output + 6, frame->session);
    write_u32(output + 10, frame->sequence);
    memcpy(output + 14, frame->payload, frame->length);
    write_u32(output + 14 + frame->length, bt_crc32(output + 2, 12 + frame->length));
    *written = BT_FRAME_OVERHEAD + frame->length;
    return true;
}

bool bt_decode_one(const uint8_t *bytes, size_t length, bt_frame *frame) {
    if (!bytes || !frame || length < BT_FRAME_OVERHEAD ||
        bytes[0] != 0xb7 || bytes[1] != 0x54 || bytes[2] != BT_VERSION)
        return false;
    uint16_t payload_length = read_u16(bytes + 4);
    if (payload_length > BT_MAX_PAYLOAD || length != BT_FRAME_OVERHEAD + payload_length ||
        !valid_length(bytes[3], payload_length) ||
        read_u32(bytes + 14 + payload_length) != bt_crc32(bytes + 2, 12 + payload_length))
        return false;
    frame->type = bytes[3];
    frame->length = payload_length;
    frame->session = read_u32(bytes + 6);
    frame->sequence = read_u32(bytes + 10);
    memcpy(frame->payload, bytes + 14, payload_length);
    return true;
}

bool bt_decoder_push(bt_decoder *decoder, uint8_t byte, bt_frame *frame) {
    if (!decoder || !frame) return false;
    if (decoder->used == BT_MAX_FRAME) {
        memmove(decoder->buffer, decoder->buffer + 1, --decoder->used);
        ++decoder->rejected;
    }
    decoder->buffer[decoder->used++] = byte;
    while (decoder->used >= 2) {
        if (decoder->buffer[0] != 0xb7 || decoder->buffer[1] != 0x54) {
            memmove(decoder->buffer, decoder->buffer + 1, --decoder->used);
            ++decoder->rejected;
            continue;
        }
        if (decoder->used < 6) break;
        uint16_t payload_length = read_u16(decoder->buffer + 4);
        if (decoder->buffer[2] != BT_VERSION || payload_length > BT_MAX_PAYLOAD ||
            !valid_length(decoder->buffer[3], payload_length)) {
            memmove(decoder->buffer, decoder->buffer + 1, --decoder->used);
            ++decoder->rejected;
            continue;
        }
        size_t frame_length = BT_FRAME_OVERHEAD + payload_length;
        if (decoder->used < frame_length) break;
        if (bt_decode_one(decoder->buffer, frame_length, frame)) {
            decoder->used -= frame_length;
            memmove(decoder->buffer, decoder->buffer + frame_length, decoder->used);
            return true;
        }
        memmove(decoder->buffer, decoder->buffer + 1, --decoder->used);
        ++decoder->rejected;
    }
    return false;
}
