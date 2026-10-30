#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>
int32_t b041_val_bitlib_01_app(void* context) {
    UNUSED(context);
    static const uint8_t packet[3] = {0x1CU,0x4BU,0xA0U};
    static const uint8_t expected_order[4] = {3U,0U,1U,2U};
    static const uint16_t expected_values[4] = {3U,17U,5U,26U};
    uint16_t readings[4] = {0U,0U,0U,0U};
    size_t cursor = 3U;
    for(size_t step = 0; step < 4U; ++step) {
        furi_check(cursor == expected_order[step]);
        readings[cursor] = bit_lib_get_bits_16(packet, cursor * 5U, 5U);
        bit_lib_increment_index(cursor, 4U);
    }
    furi_check(cursor == 3U);
    for(size_t slot = 0; slot < 4U; ++slot) furi_check(readings[slot] == expected_values[slot]);
    return 0;
}