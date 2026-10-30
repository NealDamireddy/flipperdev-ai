#include <furi.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/hex.h>
#include <lib/toolbox/varint.h>
#include <stdint.h>
#include <string.h>

#define MAX_PAYLOAD_SIZE 130U
#define FRAME_BUFFER_SIZE 139U

typedef enum {
    HeaderIncomplete,
    HeaderInvalid,
    HeaderReady,
} HeaderResult;

typedef enum {
    FeedNeedMore,
    FeedInvalid,
    FeedComplete,
} FeedResult;

typedef struct {
    uint8_t bytes[FRAME_BUFFER_SIZE];
    size_t stored;
    size_t prefix_size;
    size_t frame_size;
    uint32_t payload_size;
    bool failed;
    bool complete;
} FrameDecoder;

static HeaderResult inspect_header(
    const uint8_t* bytes,
    size_t stored,
    size_t output_capacity,
    size_t* prefix_size,
    uint32_t* payload_size,
    size_t* frame_size) {
    if(stored == 0U) {
        return HeaderIncomplete;
    }
    for(size_t i = 0U; i < stored && i < 5U; i++) {
        uint8_t byte = bytes[i];
        if(i == 4U && (byte & 0xF0U) != 0U) {
            return HeaderInvalid;
        }
        if((byte & 0x80U) == 0U) {
            size_t prefix = i + 1U;
            if(i > 0U && (byte & 0x7FU) == 0U) {
                return HeaderInvalid;
            }
            uint32_t size = 0U;
            if(varint_uint32_unpack(&size, bytes, prefix) != prefix) {
                return HeaderInvalid;
            }
            if(size > MAX_PAYLOAD_SIZE || size > output_capacity) {
                return HeaderInvalid;
            }
            size_t total = prefix + (size_t)size + 4U;
            if(total > FRAME_BUFFER_SIZE) {
                return HeaderInvalid;
            }
            *prefix_size = prefix;
            *payload_size = size;
            *frame_size = total;
            return HeaderReady;
        }
    }
    if(stored >= 5U) {
        return HeaderInvalid;
    }
    return HeaderIncomplete;
}

static bool decode_frame(
    const uint8_t* frame,
    size_t frame_size,
    uint8_t* output,
    size_t capacity,
    size_t* output_size) {
    if(frame == NULL || output == NULL || output_size == NULL || frame_size < 5U) {
        return false;
    }
    size_t prefix_size = 0U;
    size_t expected_size = 0U;
    uint32_t payload_size = 0U;
    HeaderResult header = inspect_header(
        frame, frame_size < 5U ? frame_size : 5U, capacity, &prefix_size, &payload_size, &expected_size);
    if(header != HeaderReady || expected_size != frame_size) {
        return false;
    }
    size_t crc_offset = prefix_size + (size_t)payload_size;
    uint32_t expected_crc = (uint32_t)frame[crc_offset] |
                            ((uint32_t)frame[crc_offset + 1U] << 8U) |
                            ((uint32_t)frame[crc_offset + 2U] << 16U) |
                            ((uint32_t)frame[crc_offset + 3U] << 24U);
    if(crc32_calc_buffer(0U, frame, crc_offset) != expected_crc) {
        return false;
    }
    memcpy(output, frame + prefix_size, payload_size);
    *output_size = payload_size;
    return true;
}

static void reset_decoder(FrameDecoder* decoder) {
    memset(decoder, 0, sizeof(*decoder));
}

static FeedResult feed_frame(
    FrameDecoder* decoder,
    const uint8_t* chunk,
    size_t chunk_size,
    uint8_t* output,
    size_t output_capacity,
    size_t* output_size,
    size_t* consumed) {
    if(decoder == NULL || output == NULL || output_size == NULL || consumed == NULL ||
       (chunk == NULL && chunk_size != 0U)) {
        return FeedInvalid;
    }
    *consumed = 0U;
    if(decoder->failed) {
        return FeedInvalid;
    }
    if(decoder->complete) {
        return FeedComplete;
    }
    while(*consumed < chunk_size) {
        if(decoder->stored >= sizeof(decoder->bytes)) {
            decoder->failed = true;
            return FeedInvalid;
        }
        decoder->bytes[decoder->stored] = chunk[*consumed];
        decoder->stored++;
        (*consumed)++;
        size_t prefix_size = 0U;
        size_t frame_size = 0U;
        uint32_t payload_size = 0U;
        HeaderResult header = inspect_header(
            decoder->bytes,
            decoder->stored,
            output_capacity,
            &prefix_size,
            &payload_size,
            &frame_size);
        if(header == HeaderInvalid) {
            decoder->failed = true;
            return FeedInvalid;
        }
        if(header == HeaderReady) {
            decoder->prefix_size = prefix_size;
            decoder->payload_size = payload_size;
            decoder->frame_size = frame_size;
            if(decoder->stored == decoder->frame_size) {
                size_t crc_offset = decoder->prefix_size + (size_t)decoder->payload_size;
                uint32_t expected_crc = (uint32_t)decoder->bytes[crc_offset] |
                                        ((uint32_t)decoder->bytes[crc_offset + 1U] << 8U) |
                                        ((uint32_t)decoder->bytes[crc_offset + 2U] << 16U) |
                                        ((uint32_t)decoder->bytes[crc_offset + 3U] << 24U);
                uint32_t actual_crc = crc32_calc_buffer(0U, decoder->bytes, crc_offset);
                if(actual_crc != expected_crc) {
                    decoder->failed = true;
                    return FeedInvalid;
                }
                memcpy(output, decoder->bytes + decoder->prefix_size, decoder->payload_size);
                *output_size = decoder->payload_size;
                decoder->complete = true;
                return FeedComplete;
            }
        }
    }
    return FeedNeedMore;
}

static FeedResult finish_frame(FrameDecoder* decoder) {
    if(decoder->complete) {
        return FeedComplete;
    }
    decoder->failed = true;
    return FeedInvalid;
}

static void append_crc(uint8_t* frame, size_t prefix_size, size_t payload_size) {
    uint32_t crc = crc32_calc_buffer(0U, frame, prefix_size + payload_size);
    size_t offset = prefix_size + payload_size;
    frame[offset] = (uint8_t)crc;
    frame[offset + 1U] = (uint8_t)(crc >> 8U);
    frame[offset + 2U] = (uint8_t)(crc >> 16U);
    frame[offset + 3U] = (uint8_t)(crc >> 24U);
}

static void preserve_decode_failure(const uint8_t* frame, size_t frame_size, uint8_t* output, size_t capacity) {
    size_t output_size = 777U;
    output[0] = 0x5AU;
    furi_check(!decode_frame(frame, frame_size, output, capacity, &output_size));
    furi_check(output_size == 777U && output[0] == 0x5AU);
}

static void verify_incremental_decode(const uint8_t* frame, size_t frame_size, const uint8_t* expected, size_t expected_size) {
    FrameDecoder decoder = {0};
    uint8_t output[MAX_PAYLOAD_SIZE] = {0U};
    output[0] = 0x5AU;
    size_t output_size = 777U;
    size_t consumed = 0U;
    FeedResult result = feed_frame(&decoder, frame, 1U, output, sizeof(output), &output_size, &consumed);
    furi_check(result == FeedNeedMore && consumed == 1U);
    furi_check(output_size == 777U && output[0] == 0x5AU);
    result = feed_frame(&decoder, frame + 1U, 3U, output, sizeof(output), &output_size, &consumed);
    furi_check(result == FeedNeedMore && consumed == 3U);
    furi_check(output_size == 777U && output[0] == 0x5AU);
    result = feed_frame(
        &decoder,
        frame + 4U,
        frame_size - 4U,
        output,
        sizeof(output),
        &output_size,
        &consumed);
    furi_check(result == FeedComplete && consumed == frame_size - 4U);
    furi_check(output_size == expected_size && memcmp(output, expected, expected_size) == 0);
    furi_check(finish_frame(&decoder) == FeedComplete);
}

static void verify_partial_and_error_states(const uint8_t* frame, size_t frame_size) {
    FrameDecoder decoder = {0};
    uint8_t output[MAX_PAYLOAD_SIZE] = {0U};
    output[0] = 0x5AU;
    size_t output_size = 777U;
    size_t consumed = 0U;
    FeedResult result = feed_frame(&decoder, frame, 1U, output, sizeof(output), &output_size, &consumed);
    furi_check(result == FeedNeedMore && consumed == 1U);
    furi_check(finish_frame(&decoder) == FeedInvalid);
    furi_check(output_size == 777U && output[0] == 0x5AU);
    reset_decoder(&decoder);
    result = feed_frame(&decoder, frame, frame_size - 1U, output, sizeof(output), &output_size, &consumed);
    furi_check(result == FeedNeedMore && consumed == frame_size - 1U);
    furi_check(finish_frame(&decoder) == FeedInvalid);
    furi_check(output_size == 777U && output[0] == 0x5AU);
}

int32_t b005_train_var_01_app(void* p) {
    UNUSED(p);
    FuriString* text = furi_string_alloc_set_str("A1B2C3");
    uint8_t payload[3] = {0U};
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(text), payload));
    uint8_t frame[8] = {0U};
    size_t prefix_size = varint_uint32_pack(3U, frame);
    memcpy(frame + prefix_size, payload, sizeof(payload));
    uint32_t full_crc = crc32_calc_buffer(0U, frame, prefix_size + sizeof(payload));
    uint32_t chained_crc = crc32_calc_buffer(0U, frame, prefix_size);
    chained_crc = crc32_calc_buffer(chained_crc, payload, sizeof(payload));
    furi_check(full_crc == chained_crc && prefix_size == 1U && frame[0] == 3U);
    furi_check(full_crc == 0x3FD51895U);
    uint8_t decoded[3] = {0U};
    size_t decoded_size = 999U;
    frame[4] = (uint8_t)full_crc;
    frame[5] = (uint8_t)(full_crc >> 8U);
    frame[6] = (uint8_t)(full_crc >> 16U);
    frame[7] = (uint8_t)(full_crc >> 24U);
    furi_check(decode_frame(frame, sizeof(frame), decoded, sizeof(decoded), &decoded_size));
    furi_check(decoded_size == sizeof(payload) && memcmp(decoded, payload, sizeof(payload)) == 0);

    uint8_t payload130[MAX_PAYLOAD_SIZE];
    for(size_t i = 0U; i < sizeof(payload130); i++) {
        payload130[i] = (uint8_t)(i * 37U + 11U);
    }
    uint8_t long_frame[FRAME_BUFFER_SIZE] = {0U};
    size_t long_prefix = varint_uint32_pack((uint32_t)sizeof(payload130), long_frame);
    furi_check(long_prefix == 2U && long_frame[0] == 0x82U && long_frame[1] == 0x01U);
    memcpy(long_frame + long_prefix, payload130, sizeof(payload130));
    append_crc(long_frame, long_prefix, sizeof(payload130));
    size_t long_size = long_prefix + sizeof(payload130) + 4U;
    uint8_t long_decoded[MAX_PAYLOAD_SIZE] = {0U};
    size_t long_decoded_size = 999U;
    furi_check(decode_frame(long_frame, long_size, long_decoded, sizeof(long_decoded), &long_decoded_size));
    furi_check(long_decoded_size == sizeof(payload130));
    furi_check(memcmp(long_decoded, payload130, sizeof(payload130)) == 0);
    verify_incremental_decode(long_frame, long_size, payload130, sizeof(payload130));
    verify_partial_and_error_states(long_frame, long_size);

    uint8_t with_trailer[FRAME_BUFFER_SIZE + 1U];
    memcpy(with_trailer, long_frame, long_size);
    with_trailer[long_size] = 0xA5U;
    FrameDecoder decoder = {0};
    size_t output_size = 777U;
    size_t consumed = 0U;
    FeedResult feed_result = feed_frame(
        &decoder,
        with_trailer,
        long_size + 1U,
        long_decoded,
        sizeof(long_decoded),
        &output_size,
        &consumed);
    furi_check(feed_result == FeedComplete && consumed == long_size);
    furi_check(output_size == sizeof(payload130));
    furi_check(with_trailer[consumed] == 0xA5U);

    uint8_t bad_crc[FRAME_BUFFER_SIZE];
    memcpy(bad_crc, long_frame, long_size);
    bad_crc[long_size - 1U] ^= 1U;
    reset_decoder(&decoder);
    long_decoded[0] = 0x5AU;
    output_size = 777U;
    feed_result = feed_frame(
        &decoder,
        bad_crc,
        long_size,
        long_decoded,
        sizeof(long_decoded),
        &output_size,
        &consumed);
    furi_check(feed_result == FeedInvalid && consumed == long_size);
    furi_check(output_size == 777U && long_decoded[0] == 0x5AU);
    reset_decoder(&decoder);
    output_size = 777U;
    feed_result = feed_frame(
        &decoder,
        long_frame,
        long_size,
        long_decoded,
        sizeof(long_decoded),
        &output_size,
        &consumed);
    furi_check(feed_result == FeedComplete && consumed == long_size);
    furi_check(output_size == sizeof(payload130));
    furi_check(memcmp(long_decoded, payload130, sizeof(payload130)) == 0);

    uint8_t trailing[FRAME_BUFFER_SIZE + 1U];
    memcpy(trailing, long_frame, long_size);
    trailing[long_size] = 0U;
    preserve_decode_failure(trailing, long_size + 1U, long_decoded, sizeof(long_decoded));
    const uint8_t invalid_width[5] = {0x80U, 0x80U, 0x80U, 0x80U, 0x10U};
    preserve_decode_failure(invalid_width, sizeof(invalid_width), long_decoded, sizeof(long_decoded));
    const uint8_t over_capacity[2] = {0x83U, 0x01U};
    reset_decoder(&decoder);
    output_size = 777U;
    feed_result = feed_frame(
        &decoder,
        over_capacity,
        sizeof(over_capacity),
        long_decoded,
        sizeof(long_decoded),
        &output_size,
        &consumed);
    furi_check(feed_result == FeedInvalid && consumed == sizeof(over_capacity));
    furi_check(output_size == 777U && long_decoded[0] == 0x5AU);
    furi_string_free(text);
    return 0;
}
