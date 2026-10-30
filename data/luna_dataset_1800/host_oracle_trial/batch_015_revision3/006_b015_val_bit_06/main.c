#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_06_main(void* context) {
    UNUSED(context);
    const uint8_t valid[] = {0x12U, 0x34U, 0x56U};
    const uint8_t invalid[] = {0x1AU, 0x23U};
    bool is_bcd = false;
    uint64_t decimal = bit_lib_bytes_to_num_bcd(valid, 3U, &is_bcd);
    furi_check(is_bcd && decimal == 123456U);
    decimal = bit_lib_bytes_to_num_bcd(invalid, 2U, &is_bcd);
    UNUSED(decimal);
    furi_check(!is_bcd);
    return 0;
}
