#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>
int32_t b043_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    static const uint8_t wire[12] = {0x81U,0x05U,0x90U,0xBEU,0x93U,0x13U,0xDEU,0x56U,0x69U,0x6CU,0x23U,0x03U};
    BitBuffer* source = bit_buffer_alloc(10U);
    BitBuffer* segment = bit_buffer_alloc(2U);
    furi_check(source && segment);
    bit_buffer_reset(source);
    bit_buffer_copy_bytes_with_parity(source, wire, 90U);
    furi_check(bit_buffer_get_size(source) == 80U);
    const uint8_t* source_data = bit_buffer_get_data(source);
    const uint8_t* source_parity = bit_buffer_get_parity(source);
    furi_check(source_data[7] == 0xD2U && source_data[8] == 0x6CU);
    const bool parity7 = (source_parity[0] & 0x80U) != 0U;
    const bool parity8 = (source_parity[1] & 0x01U) != 0U;
    furi_check(!parity7 && parity8);

    bit_buffer_reset(segment);
    bit_buffer_set_size_bytes(segment, 2U);
    bit_buffer_set_byte_with_parity(segment, 0U, source_data[7], parity7);
    bit_buffer_set_byte_with_parity(segment, 1U, source_data[8], parity8);
    uint8_t output[3] = {0U,0U,0U};
    size_t bits_written = 0U;
    bit_buffer_write_bytes_with_parity(segment, output, sizeof(output), &bits_written);
    static const uint8_t expected[3] = {0xD2U,0xD8U,0x02U};
    furi_check(bits_written == 18U);
    for(size_t i = 0; i < sizeof(expected); ++i) furi_check(output[i] == expected[i]);
    bit_buffer_free(segment);
    bit_buffer_free(source);
    return 0;
}