#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>
static bool serialize_record(const uint8_t* input, uint8_t* output) {
    if(bit_lib_get_bits(input, 0U, 4U) != 0xAU) return false;
    bit_lib_copy_bits(output, 4U, 4U, input, 4U);
    bit_lib_copy_bits(output, 8U, 8U, input, 8U);
    bit_lib_copy_bits(output, 16U, 8U, input, 20U);
    return true;
}
int32_t b039_val_bitlib_03_app(void* context) {
    UNUSED(context);
    static const uint8_t input[4] = {0xA6U,0xD3U,0x5CU,0xE1U};
    uint8_t output[4] = {0x50U,0xA5U,0x5AU,0x0BU};
    furi_check(serialize_record(input, output));
    static const uint8_t expected[4] = {0x56U,0xD3U,0xCEU,0x0BU};
    for(size_t i = 0; i < sizeof(output); ++i) furi_check(output[i] == expected[i]);
    uint8_t malformed[4] = {0x26U,0xD3U,0x5CU,0xE1U};
    uint8_t sentinel[4] = {0x12U,0x34U,0x56U,0x78U};
    furi_check(!serialize_record(malformed, sentinel));
    static const uint8_t unchanged[4] = {0x12U,0x34U,0x56U,0x78U};
    for(size_t i = 0; i < sizeof(sentinel); ++i) furi_check(sentinel[i] == unchanged[i]);
    return 0;
}