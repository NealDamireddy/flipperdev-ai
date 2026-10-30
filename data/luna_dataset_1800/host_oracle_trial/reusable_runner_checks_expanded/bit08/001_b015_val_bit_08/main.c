#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_08_main(void* context) {
    UNUSED(context);
    uint8_t frame[4] = {0xD6U, 0x39U, 0xA5U, 0x00U};
    uint8_t prefix = bit_lib_get_bits(frame, 0U, 3U);
    uint16_t suffix = bit_lib_get_bits_16(frame, 13U, 11U);
    bit_lib_reverse_bits(frame, 3U, 10U);
    furi_check(bit_lib_get_bits_16(frame, 3U, 10U) == 0x38DU);
    furi_check(bit_lib_get_bits(frame, 0U, 3U) == prefix);
    furi_check(bit_lib_get_bits_16(frame, 13U, 11U) == suffix);
    furi_check(frame[0] == 0xDCU && frame[1] == 0x69U && frame[2] == 0xA5U);
    return 0;
}
