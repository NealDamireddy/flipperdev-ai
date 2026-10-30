#include <furi.h>
#include <lib/toolbox/varint.h>
#include <lib/toolbox/crc32_calc.h>
#include <string.h>

typedef struct {
    uint32_t committed_known;
    uint32_t skipped_unknown;
    uint32_t rejected_crc;
    uint32_t last_sequence;
    uint8_t last_type;
    uint8_t last_payload[8];
    uint32_t last_payload_size;
    size_t cursor;
} ParseResult;

static bool read_terminated_varint(
    const uint8_t* bytes,
    size_t size,
    size_t* cursor,
    uint32_t* value) {
    if(*cursor >= size) return false;
    size_t width = 0U;
    bool terminated = false;
    while(width < 5U && (*cursor + width) < size) {
        uint8_t byte = bytes[*cursor + width];
        width++;
        if((byte & 0x80U) == 0U) {
            terminated = true;
            break;
        }
    }
    if(!terminated) return false;
    size_t consumed = varint_uint32_unpack(value, &bytes[*cursor], width);
    if(consumed != width) return false;
    *cursor += consumed;
    return true;
}

static bool parse_records(const uint8_t* bytes, size_t size, ParseResult* result) {
    furi_check(bytes && result);
    memset(result, 0, sizeof(*result));
    size_t cursor = 0U;
    uint32_t records = 0U;
    while(cursor < size && records < 3U) {
        size_t frame_start = cursor;
        uint8_t type = bytes[cursor++];
        uint32_t sequence = 0U;
        uint32_t payload_size = 0U;
        if(!read_terminated_varint(bytes, size, &cursor, &sequence)) return false;
        if(!read_terminated_varint(bytes, size, &cursor, &payload_size)) return false;
        if(payload_size > 8U || payload_size > (size - cursor)) return false;
        size_t checksum_input_size = (cursor - frame_start) + (size_t)payload_size;
        if((size - cursor - (size_t)payload_size) < 4U) return false;
        const uint8_t* payload = &bytes[cursor];
        cursor += (size_t)payload_size;
        uint32_t stored_crc = (uint32_t)bytes[cursor] |
                              ((uint32_t)bytes[cursor + 1U] << 8U) |
                              ((uint32_t)bytes[cursor + 2U] << 16U) |
                              ((uint32_t)bytes[cursor + 3U] << 24U);
        uint32_t actual_crc = crc32_calc_buffer(0U, &bytes[frame_start], checksum_input_size);
        cursor += 4U;
        records++;
        if(stored_crc != actual_crc) {
            result->rejected_crc++;
            continue;
        }
        if(type != 0x31U) {
            result->skipped_unknown++;
            continue;
        }
        if(payload_size != 3U) return false;
        result->committed_known++;
        result->last_type = type;
        result->last_sequence = sequence;
        result->last_payload_size = payload_size;
        memcpy(result->last_payload, payload, payload_size);
    }
    result->cursor = cursor;
    return cursor == size && records == 3U;
}

int32_t b019_train_journal_parser_01_main(void* context) {
    UNUSED(context);
    const uint8_t stream[] = {
        0x31U, 0xACU, 0x02U, 0x03U, 0x41U, 0x42U, 0x43U, 0xD9U, 0x86U, 0x11U, 0xC9U,
        0xE0U, 0x02U, 0x02U, 0x10U, 0x20U, 0xBEU, 0x1EU, 0xD7U, 0x36U,
        0x31U, 0xACU, 0x02U, 0x03U, 0x41U, 0x42U, 0x43U, 0xD9U, 0x86U, 0x11U, 0xC8U,
    };
    ParseResult result;
    furi_check(parse_records(stream, sizeof(stream), &result));
    furi_check(result.committed_known == 1U && result.skipped_unknown == 1U);
    furi_check(result.rejected_crc == 1U && result.cursor == 31U);
    furi_check(result.last_type == 0x31U && result.last_sequence == 300U);
    furi_check(result.last_payload_size == 3U);
    furi_check(result.last_payload[0] == 0x41U && result.last_payload[1] == 0x42U && result.last_payload[2] == 0x43U);
    return 0;
}
