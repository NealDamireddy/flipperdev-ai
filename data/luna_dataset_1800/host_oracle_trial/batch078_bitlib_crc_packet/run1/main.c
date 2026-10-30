#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    uint8_t sensor_id;
    uint8_t value;
} SensorRecord;

static bool read_wire_bit(const BitBuffer* wire, size_t bit_offset) {
    return (bit_buffer_get_byte_from_bit(wire, bit_offset) & 1U) != 0U;
}

static bool parse_sensor_packet(const BitBuffer* wire, SensorRecord* published) {
    const size_t wire_bits = bit_buffer_get_size(wire);
    if(wire_bits != 43U) {
        return false;
    }
    if(!read_wire_bit(wire, 0U) || read_wire_bit(wire, 1U) || !read_wire_bit(wire, 2U)) {
        return false;
    }
    uint8_t packet[5] = {0U, 0U, 0U, 0U, 0U};
    for(size_t index = 0U; index < sizeof(packet); index++) {
        const size_t bit_offset = 3U + index * 8U;
        if(bit_offset + 8U > wire_bits) {
            return false;
        }
        packet[index] = bit_buffer_get_byte_from_bit(wire, bit_offset);
    }
    if(packet[0] != 0xA5U || packet[1] != 0x02U) {
        return false;
    }
    const uint16_t actual_crc = bit_lib_crc8(packet, 4U, 0x07U, 0U, false, false, 0U);
    if(actual_crc != packet[4]) {
        return false;
    }
    const SensorRecord staged = {.sensor_id = packet[2], .value = packet[3]};
    *published = staged;
    return true;
}

int32_t b078_val_bitlib_unaligned_crc_packet_atomic_01_app(void* context) {
    (void)context;
    static const uint8_t valid_wire[7] = {0x2DU, 0x15U, 0x60U, 0x21U, 0x73U, 0x00U, 0x00U};
    uint8_t bad_wire[7];
    memcpy(bad_wire, valid_wire, sizeof(bad_wire));
    bad_wire[35U / 8U] ^= (uint8_t)(1U << (35U % 8U));
    BitBuffer* wire = bit_buffer_alloc(sizeof(valid_wire));
    furi_check(wire);
    bit_buffer_reset(wire);
    bit_buffer_copy_bits(wire, valid_wire, 43U);
    SensorRecord published = {.sensor_id = 0x11U, .value = 0x22U};
    furi_check(parse_sensor_packet(wire, &published));
    furi_check(published.sensor_id == 0x2CU && published.value == 0x64U);
    const SensorRecord committed = published;
    bit_buffer_reset(wire);
    bit_buffer_copy_bits(wire, bad_wire, 43U);
    furi_check(!parse_sensor_packet(wire, &published));
    furi_check(published.sensor_id == committed.sensor_id && published.value == committed.value);
    bit_buffer_free(wire);
    return 0;
}
