#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_02_main(void* context) {
    UNUSED(context);
    const uint8_t frame[9] = {0xD3U, 0x6AU, 0x95U, 0xE2U, 0x47U, 0xB8U, 0x10U, 0xC0U, 0x00U};
    uint32_t format_id = bit_lib_get_bits_32(frame, 5U, 29U);
    uint32_t sample_counter = bit_lib_get_bits_32(frame, 35U, 29U);
    furi_check(format_id == 0x0DAA5789U);
    furi_check(!bit_lib_get_bit(frame, 34U));
    furi_check(sample_counter == 0x07B810C0U);
    return 0;
}
