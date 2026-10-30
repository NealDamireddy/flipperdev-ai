#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>

static bool read_wire_bit(const BitBuffer* input, size_t bit_count, size_t* cursor, bool* bit) {
    if(*cursor >= bit_count) {
        return false;
    }
    *bit = (bit_buffer_get_byte_from_bit(input, *cursor) & 1U) != 0U;
    (*cursor)++;
    return true;
}

static bool read_wire_byte(const BitBuffer* input, size_t bit_count, size_t* cursor, uint8_t* value) {
    uint8_t result = 0U;
    for(size_t index = 0U; index < 8U; index++) {
        bool bit = false;
        if(!read_wire_bit(input, bit_count, cursor, &bit)) {
            return false;
        }
        if(bit) {
            result |= (uint8_t)(1U << index);
        }
    }
    *value = result;
    return true;
}

static bool parse_frame(const BitBuffer* input, size_t bit_count, BitBuffer* payload) {
    size_t cursor = 0U;
    uint8_t opening = 0U;
    if(!read_wire_byte(input, bit_count, &cursor, &opening) || opening != 0x7EU) {
        return false;
    }
    uint8_t payload_length = 0U;
    for(size_t index = 0U; index < 4U; index++) {
        bool bit = false;
        if(!read_wire_bit(input, bit_count, &cursor, &bit)) {
            return false;
        }
        if(bit) {
            payload_length |= (uint8_t)(1U << index);
        }
    }
    if(payload_length != 8U) {
        return false;
    }
    size_t consecutive_ones = 0U;
    for(size_t produced = 0U; produced < payload_length; produced++) {
        if(consecutive_ones == 5U) {
            bool stuffed = true;
            if(!read_wire_bit(input, bit_count, &cursor, &stuffed) || stuffed) {
                return false;
            }
            consecutive_ones = 0U;
        }
        bool bit = false;
        if(!read_wire_bit(input, bit_count, &cursor, &bit)) {
            return false;
        }
        bit_buffer_append_bit(payload, bit);
        consecutive_ones = bit ? consecutive_ones + 1U : 0U;
    }
    if(consecutive_ones == 5U) {
        bool stuffed = true;
        if(!read_wire_bit(input, bit_count, &cursor, &stuffed) || stuffed) {
            return false;
        }
    }
    if(cursor + 8U != bit_count) {
        return false;
    }
    uint8_t closing = 0U;
    if(!read_wire_byte(input, bit_count, &cursor, &closing) || closing != 0x7EU) {
        return false;
    }
    return cursor == bit_count;
}

int32_t b070_val_bitbuffer_flag_unstuff_01_app(void* context) {
    (void)context;
    static const uint8_t wire_storage[5] = {0x7EU, 0x88U, 0xCFU, 0x0FU, 0x00U};
    BitBuffer* input = bit_buffer_alloc(sizeof(wire_storage));
    BitBuffer* payload = bit_buffer_alloc(1U);
    furi_check(input);
    furi_check(payload);
    bit_buffer_reset(input);
    bit_buffer_reset(payload);
    bit_buffer_copy_bits(input, wire_storage, 29U);
    furi_check(bit_buffer_get_size(input) == 29U);
    furi_check(parse_frame(input, 29U, payload));
    furi_check(bit_buffer_get_size(payload) == 8U);
    furi_check(bit_buffer_get_byte(payload, 0U) == 0xF8U);
    bit_buffer_free(payload);
    bit_buffer_free(input);
    return 0;
}
