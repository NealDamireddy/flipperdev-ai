#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_05_main(void* context) {
    UNUSED(context);
    uint8_t frame[4] = {0xB6U, 0xD3U, 0x80U, 0x00U};
    const uint8_t prefix = bit_lib_get_bits(frame, 0U, 3U);
    const uint8_t tail0 = frame[2]; const uint8_t tail1 = frame[3];
    size_t compacted = bit_lib_remove_bit_every_nth(frame, 3U, 13U, 5U);
    furi_check(compacted == 11U);
    furi_check(bit_lib_get_bits_16(frame, 3U, 11U) == 0x5EBU);
    furi_check(bit_lib_get_bits(frame, 0U, 3U) == prefix);
    furi_check(frame[2] == tail0 && frame[3] == tail1);
    return 0;
}
