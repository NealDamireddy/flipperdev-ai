#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_01_main(void* context) {
    UNUSED(context);
    uint8_t frame[4] = {0xA6U, 0x5AU, 0xC3U, 0x00U};
    bit_lib_set_bits(frame, 5U, 0x2DU, 6U);
    furi_check(bit_lib_get_bits(frame, 0U, 5U) == 0x14U);
    furi_check(bit_lib_get_bits(frame, 5U, 6U) == 0x2DU);
    furi_check(bit_lib_get_bits_16(frame, 11U, 13U) == 0x1AC3U);
    furi_check(frame[0] == 0xA5U && frame[1] == 0xBAU && frame[2] == 0xC3U);
    return 0;
}
