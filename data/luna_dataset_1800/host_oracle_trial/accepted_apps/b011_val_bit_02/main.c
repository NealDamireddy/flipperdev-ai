#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b011_val_bit_02_main(void* context) {
    UNUSED(context);
    const uint8_t padded[4] = {0xD6U, 0x39U, 0xA5U, 0x00U};
    uint16_t field = bit_lib_get_bits_16(padded, 3U, 11U);
    furi_check(field == 0x58EU);
    return 0;
}
