import hashlib
import json
import pathlib

DATA = pathlib.Path(__file__).resolve().parents[3]
progress = json.loads((DATA / "progress.json").read_text(encoding="utf-8"))
selected_export = DATA / progress["export"]
selected_rows = {}
for line in (selected_export / "train.jsonl").read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    if row.get("accepted"):
        selected_rows[row["candidate_id"]] = row

SESSION = "01a1894c-a0f5-72f0-a65a-ce26afdba55a"

VARINT_C = r'''#include <furi.h>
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
'''

UTF8_C = r'''#include <furi.h>
#include <furi/core/string.h>
#include <stdint.h>

static bool valid_utf8_boundary(const FuriString* input, size_t offset, size_t* size_out) {
    if(input == NULL || size_out == NULL) {
        return false;
    }
    size_t size = furi_string_size(input);
    if(offset > size) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    bool boundary = offset == 0U;
    for(size_t i = 0U; i < size; i++) {
        if(i == offset && state == FuriStringUTF8StateStarting) {
            boundary = true;
        }
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) {
            return false;
        }
        if(state == FuriStringUTF8StateStarting && i + 1U == offset) {
            boundary = true;
        }
    }
    if(state != FuriStringUTF8StateStarting) {
        return false;
    }
    if(offset == size) {
        boundary = true;
    }
    if(!boundary) {
        return false;
    }
    *size_out = size;
    return true;
}

static bool label_prefix(const FuriString* input, size_t limit, FuriString* output) {
    if(input == NULL || output == NULL) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t chars = 0U;
    size_t prefix_bytes = 0U;
    size_t size = furi_string_size(input);
    for(size_t i = 0U; i < size; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) {
            return false;
        }
        if(state == FuriStringUTF8StateStarting) {
            chars++;
            if(chars <= limit) {
                prefix_bytes = i + 1U;
            }
        }
    }
    if(state != FuriStringUTF8StateStarting) {
        return false;
    }
    if(chars <= limit) {
        furi_string_set((FuriString*)output, (FuriString*)input);
        return true;
    }
    furi_string_set_n((FuriString*)output, (FuriString*)input, 0U, prefix_bytes);
    furi_string_utf8_push((FuriString*)output, 0x2026U);
    return true;
}

static bool label_page(
    const FuriString* input,
    size_t byte_offset,
    size_t max_codepoints,
    FuriString* output,
    size_t* next_offset,
    bool* more) {
    if(input == NULL || output == NULL || next_offset == NULL || more == NULL || max_codepoints == 0U) {
        return false;
    }
    size_t size = 0U;
    if(!valid_utf8_boundary(input, byte_offset, &size)) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t seen = 0U;
    size_t end = byte_offset;
    for(size_t i = byte_offset; i < size; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateStarting) {
            seen++;
            end = i + 1U;
            if(seen == max_codepoints) {
                break;
            }
        }
    }
    FuriString* staged = furi_string_alloc();
    furi_string_set_n(staged, (FuriString*)input, byte_offset, end - byte_offset);
    furi_string_set(output, staged);
    furi_string_free(staged);
    *next_offset = end;
    *more = end < size;
    return true;
}

static bool label_wrap_line(
    const FuriString* input,
    size_t byte_offset,
    size_t max_codepoints,
    FuriString* output,
    size_t* next_offset,
    bool* more) {
    if(input == NULL || output == NULL || next_offset == NULL || more == NULL || max_codepoints == 0U) {
        return false;
    }
    size_t size = 0U;
    if(!valid_utf8_boundary(input, byte_offset, &size)) {
        return false;
    }
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t count = 0U;
    size_t end = byte_offset;
    size_t next = byte_offset;
    size_t last_space = SIZE_MAX;
    bool forced_break = false;
    for(size_t i = byte_offset; i < size; i++) {
        uint8_t byte = furi_string_get_char(input, i);
        if(state == FuriStringUTF8StateStarting && byte == '\n') {
            end = i;
            next = i + 1U;
            forced_break = true;
            break;
        }
        if(state == FuriStringUTF8StateStarting && byte == ' ') {
            last_space = i;
        }
        furi_string_utf8_decode(byte, &state, &value);
        if(state == FuriStringUTF8StateStarting) {
            count++;
            end = i + 1U;
            if(count == max_codepoints) {
                next = end;
                break;
            }
        }
    }
    if(!forced_break && count < max_codepoints) {
        end = size;
        next = size;
    } else if(!forced_break && last_space != SIZE_MAX) {
        end = last_space;
        next = last_space + 1U;
    }
    FuriString* staged = furi_string_alloc();
    furi_string_set_n(staged, (FuriString*)input, byte_offset, end - byte_offset);
    furi_string_set(output, staged);
    furi_string_free(staged);
    *next_offset = next;
    *more = next < size;
    return true;
}

static void verify_wrapping(void) {
    FuriString* source = furi_string_alloc_set_str("one two\nécole-wide");
    FuriString* line = furi_string_alloc_set_str("prior");
    size_t next = 999U;
    bool more = false;
    furi_check(label_wrap_line(source, 0U, 6U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "one") && next == 4U && more);
    furi_check(label_wrap_line(source, next, 6U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "two") && next == 8U && more);
    furi_check(label_wrap_line(source, next, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "école") && next == 14U && more);
    furi_check(label_wrap_line(source, next, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "-wide") && next == 19U && !more);
    furi_string_set_str(line, "preserved");
    next = 777U;
    more = true;
    furi_check(!label_wrap_line(source, 9U, 5U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "preserved") && next == 777U && more);
    furi_check(!label_wrap_line(source, 0U, 0U, line, &next, &more));
    furi_check(furi_string_equal_str(line, "preserved") && next == 777U && more);
    furi_string_free(line);
    furi_string_free(source);
}

int32_t b024_train_string_01_app(void* p) {
    UNUSED(p);
    FuriString* source = furi_string_alloc_set_str("Alárm-49");
    FuriString* result = furi_string_alloc_set_str("prior");
    furi_check(label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    furi_check(furi_string_utf8_length(result) == 7U);
    FuriString* page = furi_string_alloc_set_str("prior");
    FuriString* joined = furi_string_alloc();
    size_t next = 999U;
    bool more = false;
    furi_check(label_page(source, 0U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "Alá") && next == 4U && more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(label_page(source, next, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "rm-") && next == 7U && more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(label_page(source, next, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "49") && next == 9U && !more);
    furi_string_cat(joined, furi_string_get_cstr(page));
    furi_check(furi_string_equal(joined, source));
    furi_string_set_str(page, "keep");
    next = 777U;
    more = false;
    furi_check(!label_page(source, 3U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U && !more);
    furi_check(!label_page(source, 0U, 0U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U);
    const char incomplete_bytes[] = {'A', (char)0xC3, '\0'};
    furi_string_set_str(source, incomplete_bytes);
    furi_check(!label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    next = 777U;
    more = false;
    furi_check(!label_page(source, 0U, 3U, page, &next, &more));
    furi_check(furi_string_equal_str(page, "keep") && next == 777U && !more);
    verify_wrapping();
    furi_string_free(joined);
    furi_string_free(page);
    furi_string_free(result);
    furi_string_free(source);
    return 0;
}
'''

PROPERTY_C = r'''#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    char keys[3][64];
    char values[3][64];
    bool last[3];
    size_t calls;
} Capture;

typedef struct {
    char keys[3][64];
    char values[3][64];
    bool last[3];
    size_t count;
    size_t completed_batches;
} PropertyTable;

static void capture(const char* key, const char* value, bool last, void* context) {
    Capture* capture = context;
    furi_check(capture->calls < 3U);
    size_t index = capture->calls;
    furi_check(strlen(key) < sizeof(capture->keys[index]));
    furi_check(strlen(value) < sizeof(capture->values[index]));
    strcpy(capture->keys[index], key);
    strcpy(capture->values[index], value);
    capture->last[index] = last;
    capture->calls++;
}

static void property_table_upsert(const char* key, const char* value, bool last, void* context) {
    PropertyTable* table = context;
    size_t index = 0U;
    while(index < table->count && strcmp(table->keys[index], key) != 0) {
        index++;
    }
    if(index == table->count) {
        furi_check(table->count < 3U);
        furi_check(strlen(key) < sizeof(table->keys[index]));
        strcpy(table->keys[index], key);
        table->count++;
    }
    furi_check(strlen(value) < sizeof(table->values[index]));
    strcpy(table->values[index], value);
    table->last[index] = last;
    if(last) {
        table->completed_batches++;
    }
}

static bool property_key_has_component_prefix(const char* key, const char* prefix) {
    if(key == NULL || prefix == NULL || prefix[0] == '\0') {
        return false;
    }
    size_t key_size = strlen(key);
    size_t prefix_size = strlen(prefix);
    if(key_size < prefix_size || memcmp(key, prefix, prefix_size) != 0) {
        return false;
    }
    return key_size == prefix_size || key[prefix_size] == '/';
}

static bool property_table_emit_prefix(
    const PropertyTable* table,
    const char* prefix,
    PropertyValueCallback callback,
    void* context) {
    if(table == NULL || prefix == NULL || prefix[0] == '\0' || callback == NULL) {
        return false;
    }
    size_t match_count = 0U;
    for(size_t i = 0U; i < table->count; i++) {
        if(property_key_has_component_prefix(table->keys[i], prefix)) {
            match_count++;
        }
    }
    size_t emitted = 0U;
    for(size_t i = 0U; i < table->count; i++) {
        if(property_key_has_component_prefix(table->keys[i], prefix)) {
            emitted++;
            callback(table->keys[i], table->values[i], emitted == match_count, context);
        }
    }
    return true;
}

int32_t b032_train_property_copy_reusable_buffers_app(void* p) {
    UNUSED(p);
    Capture original = {0};
    FuriString* key = furi_string_alloc();
    FuriString* value = furi_string_alloc();
    PropertyValueContext context = {
        .key = key,
        .value = value,
        .out = capture,
        .sep = '/',
        .last = false,
        .context = &original,
    };
    property_value_out(&context, "%s:%04u", 3U, "network", "interface", "name", "ethernet-long", 7U);
    context.last = true;
    property_value_out(&context, "%s:%u", 2U, "n", "i", "up", 1U);
    furi_check(original.calls == 2U);
    furi_check(strcmp(original.keys[0], "network/interface/name") == 0);
    furi_check(strcmp(original.values[0], "ethernet-long:0007") == 0 && !original.last[0]);
    furi_check(strcmp(original.keys[1], "n/i") == 0);
    furi_check(strcmp(original.values[1], "up:1") == 0 && original.last[1]);

    PropertyTable table = {0};
    FuriString* table_key = furi_string_alloc();
    FuriString* table_value = furi_string_alloc();
    PropertyValueContext table_context = {
        .key = table_key,
        .value = table_value,
        .out = property_table_upsert,
        .sep = '/',
        .last = false,
        .context = &table,
    };
    property_value_out(&table_context, NULL, 2U, "node", "status", "booting");
    property_value_out(&table_context, NULL, 2U, "node", "rssi", "-54");
    table_context.last = true;
    property_value_out(&table_context, NULL, 2U, "node", "status", "ready");
    table_context.last = false;
    property_value_out(&table_context, NULL, 2U, "nodeish", "status", "online");
    furi_check(table.count == 3U && table.completed_batches == 1U);
    furi_check(strcmp(table.keys[0], "node/status") == 0);
    furi_check(strcmp(table.values[0], "ready") == 0 && table.last[0]);
    furi_check(strcmp(table.keys[1], "node/rssi") == 0);
    furi_check(strcmp(table.values[1], "-54") == 0 && !table.last[1]);

    Capture filtered = {0};
    furi_check(property_table_emit_prefix(&table, "node", capture, &filtered));
    furi_check(filtered.calls == 2U);
    furi_check(strcmp(filtered.keys[0], "node/status") == 0);
    furi_check(strcmp(filtered.values[0], "ready") == 0 && !filtered.last[0]);
    furi_check(strcmp(filtered.keys[1], "node/rssi") == 0);
    furi_check(strcmp(filtered.values[1], "-54") == 0 && filtered.last[1]);

    Capture decoy = {0};
    furi_check(property_table_emit_prefix(&table, "nodeish", capture, &decoy));
    furi_check(decoy.calls == 1U);
    furi_check(strcmp(decoy.keys[0], "nodeish/status") == 0);
    furi_check(decoy.last[0]);
    Capture absent = {0};
    furi_check(property_table_emit_prefix(&table, "missing", capture, &absent));
    furi_check(absent.calls == 0U);
    furi_check(!property_table_emit_prefix(&table, "", capture, &absent));
    furi_check(absent.calls == 0U);
    furi_check(strcmp(filtered.values[0], "ready") == 0 && strcmp(filtered.values[1], "-54") == 0);
    furi_check(table.count == 3U && table.completed_batches == 1U);
    furi_string_free(table_value);
    furi_string_free(table_key);
    furi_string_free(value);
    furi_string_free(key);
    return 0;
}
'''

SPECS = [
    (
        "b034_train_extend_varint_frame_validate",
        "b050_train_extend_varint_stream_feed",
        VARINT_C,
        "Extend the accepted bounded frame validator with an incremental feed state machine. Preserve every complete-frame check and fixed A1B2C3/CRC oracle. The feed function accepts arbitrary byte chunks and returns NeedMore, Invalid, or Complete plus the exact number of consumed bytes. Keep a bounded persistent decoder, validate the canonical varint and CRC before publishing any payload or output length, leave output untouched on incomplete/error input, and require reset after terminal state. Verify the 130-byte two-byte-length frame split across the length prefix and payload; a chunk containing a trailing byte must stop at the frame boundary and leave that byte unconsumed. Verify truncated prefix/frame finish as Invalid, corrupted CRC and over-capacity length preserve sentinel output, then reset and decode a valid frame again. Keep app ID, family, source bindings, and all parent checks.",
        "The parent validates one contiguous complete frame. This extension adds bounded incremental state, explicit partial/terminal results, exact consumed-byte accounting, no-commit-before-CRC semantics, and reset after failure; split-boundary and trailing-byte checks use an independent fixed payload oracle.",
        "Add a bounded incremental decoder around the accepted varint-length/CRC frame format. Retain all parent complete-frame positive and negative cases. The new decoder buffers a single frame across chunks, distinguishes NeedMore/Invalid/Complete, reports exact consumption, leaves outputs untouched before CRC success, rejects invalid/truncated/over-capacity frames, and resets for reuse.",
    ),
    (
        "b034_train_extend_utf8_label_pagination",
        "b050_train_extend_utf8_wrapped_line_page",
        UTF8_C,
        "Extend the accepted UTF-8 label app with a codepoint-bounded wrapped-line iterator. Preserve the six-codepoint truncation, existing fixed three-codepoint pages, lossless page reconstruction, and malformed/boundary rollback checks. The new iterator returns one line, next byte offset, and more flag; it prefers the last ASCII space before the codepoint limit, consumes that one wrap separator, and treats an explicit newline as a forced break. It must reject a continuation-byte offset, zero codepoint limit, or malformed UTF-8 without changing the output string or offsets. State clearly that layout is based on Unicode codepoints and ASCII separators, not grapheme clusters or pixel width. For `one two\nécole-wide`, max 6 produces `one` at next offset 4, then `two` at offset 8; max 5 produces `école` at offset 14 and `-wide` at offset 19. Keep app ID, family, and source bindings.",
        "The parent paginates a string in fixed-size codepoint chunks. This extension adds word-aware line boundaries at ASCII spaces and forced line breaks at explicit newlines while retaining byte-safe continuation offsets; fixed mixed ASCII/accented input independently checks each line and rollback on invalid offsets.",
        "Add a separate wrapped-line iterator while preserving the accepted truncator and fixed-codepoint page iterator. It must validate UTF-8 and byte boundaries first, choose a preceding ASCII word separator when a line reaches its codepoint budget, honor newline breaks, and commit line/offset outputs only after success.",
    ),
    (
        "b040_train_extend_property_upsert_table",
        "b050_train_extend_property_prefix_snapshot",
        PROPERTY_C,
        "Extend the accepted copied-property collector with stable prefix-filtered snapshot emission. Preserve the original two callback-copy snapshots and the three-entry insertion-order upsert table. Add a key filter that matches a complete component prefix: `node` matches `node/status` and `node/rssi`, but not `nodeish/status`; a prefix may match a whole key or a following slash component. Emit matching copied rows in insertion order and recompute `last` so only the final emitted row is marked, independent of stored source-batch flags. Verify a two-row `node` snapshot, a one-row `nodeish` snapshot, a valid no-match prefix, and rejection of an empty prefix without callback invocation. Confirm output copies remain valid and the source table is unchanged. Keep app ID, family, and bindings.",
        "The parent collector stores/upserts copied values and counts source batch markers. The extension provides a read-only stable view filtered by component boundary, with last-marker semantics recomputed for the emitted view and copied callback results checked after source state is reused.",
        "Add a component-boundary prefix selector and stable snapshot emitter over the accepted upsert table. Keep original property outputs intact. Filtering must preserve insertion order, exclude textual-prefix decoys such as `nodeish` for prefix `node`, leave storage unchanged, and mark only the final selected output row as last.",
    ),
]

rows = []
for parent_id, candidate_id, c_source, prompt, explanation, transformation in SPECS:
    parent = selected_rows.get(parent_id)
    if parent is None:
        raise RuntimeError(f"selected accepted parent missing: {parent_id}")
    parent_c = next(name for name in parent["exact_answer_files"] if name.endswith(".c"))
    base_files = {
        "application.fam": parent["exact_answer_files"]["application.fam"],
        parent_c: parent["exact_answer_files"][parent_c],
    }
    answer_files = {
        "application.fam": base_files["application.fam"],
        parent_c: c_source,
    }
    seed = {
        "candidate_id": candidate_id,
        "bucket": "B",
        "task_category": parent["task_category"],
        "task_family": parent["task_family"],
        "origin_type": parent["origin_type"],
        "source_repo": parent["source_repo"],
        "repo_key": parent["repo_key"],
        "source_paths": parent["source_paths"],
        "git_commit": parent["git_commit"],
        "git_blob_shas": parent["git_blob_shas"],
        "sha256_hashes": parent["sha256_hashes"],
        "license": parent["license"],
        "pin_version": parent["pin_version"],
        "developer_prompt": prompt,
        "architectural_explanation": explanation,
        "exact_answer_files": answer_files,
        "initial_broken_files": {},
    }
    rows.append({
        "task_kind": "feature_extension",
        "parent_candidate_id": parent_id,
        "transformation_description": transformation,
        "base_files": base_files,
        "generator": {
            "model": "gpt-6-luna",
            "effort": "medium",
            "method": "native_agent_authored",
            "session_id": SESSION,
        },
        "scenario": candidate_id.removeprefix("b050_train_extend_"),
        "seed": seed,
        "split": "train",
    })

out = DATA / "batches/batch_050/train_candidates.jsonl"
out.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
