#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_bit_02_main(void* context) {
    UNUSED(context);
    const uint8_t src_data[2] = {0x96U, 0xE1U}; const uint8_t dst_data[2] = {0x2DU, 0x07U};
    BitBuffer* src = bit_buffer_alloc(2U); BitBuffer* dst = bit_buffer_alloc(2U); furi_check(src && dst);
    bit_buffer_reset(src); bit_buffer_reset(dst); bit_buffer_copy_bits(src, src_data, 13U); bit_buffer_copy_bits(dst, dst_data, 13U);
    bit_buffer_set_byte_with_parity(src, 0U, 0x96U, true); bit_buffer_set_byte_with_parity(dst, 0U, 0x2DU, false);
    bit_buffer_copy(dst, src);
    furi_check(bit_buffer_get_size(dst) == 13U && bit_buffer_get_byte(dst, 0U) == 0x96U && bit_buffer_get_byte(dst, 1U) == 0xE1U);
    furi_check((bit_buffer_get_parity(src)[0] & 1U) == 1U); furi_check((bit_buffer_get_parity(dst)[0] & 1U) == 0U);
    bit_buffer_free(dst); bit_buffer_free(src);
    return 0;
}
