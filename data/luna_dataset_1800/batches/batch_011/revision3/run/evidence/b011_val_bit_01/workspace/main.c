#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b011_val_bit_01_main(void* context) {
    UNUSED(context);
    const uint64_t value = 0x12A45B7CU;
    uint8_t be[4] = {0}; uint8_t le[4] = {0};
    bit_lib_num_to_bytes_be(value, 4U, be); bit_lib_num_to_bytes_le(value, 4U, le);
    furi_check(be[0] == 0x12U && be[1] == 0xA4U && be[2] == 0x5BU && be[3] == 0x7CU);
    furi_check(le[0] == 0x7CU && le[1] == 0x5BU && le[2] == 0xA4U && le[3] == 0x12U);
    furi_check(bit_lib_bytes_to_num_be(be, 4U) == value && bit_lib_bytes_to_num_le(le, 4U) == value);
    return 0;
}
