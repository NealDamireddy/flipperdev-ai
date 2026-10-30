#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_03_main(void* context) {
    UNUSED(context);
    const uint8_t wire_byte = 0x96U;
    const uint8_t canonical = bit_lib_reverse_8_fast(wire_byte);
    uint8_t record[3] = {0xA0U, 0x55U, 0x00U};
    bit_lib_set_bits(record, 3U, canonical, 8U);
    uint8_t decoded = bit_lib_get_bits(record, 3U, 8U);
    furi_check(canonical == 0x69U && decoded == canonical);
    furi_check(bit_lib_reverse_8_fast(decoded) == wire_byte);
    return 0;
}
