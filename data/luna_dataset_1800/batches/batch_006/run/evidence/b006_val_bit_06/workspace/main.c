#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_bit_06_main(void* context) {
    UNUSED(context);
    BitBuffer* b = bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b);
    bit_buffer_set_size_bytes(b, 1U); bit_buffer_set_byte_with_parity(b, 0U, 0xD2U, true);
    furi_check(bit_buffer_get_data(b)[0] == 0xD2U && (bit_buffer_get_parity(b)[0] & 1U));
    bit_buffer_reset(b); furi_check(bit_buffer_get_size(b) == 0U && bit_buffer_get_data(b)[0] == 0U && bit_buffer_get_parity(b)[0] == 0U);
    bit_buffer_append_byte(b, 0x4BU); furi_check(bit_buffer_get_size(b) == 8U && bit_buffer_get_byte(b, 0U) == 0x4BU); bit_buffer_free(b);
    return 0;
}
