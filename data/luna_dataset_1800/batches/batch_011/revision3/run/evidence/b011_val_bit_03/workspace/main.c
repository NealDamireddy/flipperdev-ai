#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b011_val_bit_03_main(void* context) {
    UNUSED(context);
    uint8_t destination[3] = {0xAAU, 0x55U, 0x00U};
    const uint8_t source[2] = {0xD0U, 0x00U};
    bit_lib_copy_bits(destination, 3U, 4U, source, 1U);
    furi_check(destination[0] == 0xB4U && destination[1] == 0x55U);
    furi_check(bit_lib_get_bits(destination, 0U, 3U) == 0x05U);
    furi_check(bit_lib_get_bits(destination, 3U, 4U) == 0x0AU);
    furi_check(bit_lib_get_bits(destination, 7U, 8U) == 0x2AU && bit_lib_get_bit(destination, 15U));
    return 0;
}
