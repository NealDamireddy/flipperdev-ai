#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_bit_03_main(void* context) {
    UNUSED(context);
    const uint8_t prefix[1] = {0x55U}; const uint8_t suffix_source[3] = {0x12U, 0xA5U, 0xC3U};
    BitBuffer* dst = bit_buffer_alloc(3U); BitBuffer* src = bit_buffer_alloc(3U); furi_check(dst && src); bit_buffer_reset(dst); bit_buffer_reset(src);
    bit_buffer_copy_bytes(dst, prefix, 1U); bit_buffer_copy_bytes(src, suffix_source, 3U);
    bit_buffer_append_right(dst, src, 1U);
    furi_check(bit_buffer_get_size(dst) == 24U); furi_check(bit_buffer_get_byte(dst, 0U) == 0x55U && bit_buffer_get_byte(dst, 1U) == 0xA5U && bit_buffer_get_byte(dst, 2U) == 0xC3U);
    bit_buffer_free(src); bit_buffer_free(dst);
    return 0;
}
