#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_bit_05_main(void* context) {
    UNUSED(context);
    const uint8_t input[2] = {0x21U, 0x43U}; uint8_t out[2] = {0U, 0U};
    BitBuffer* b = bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b); bit_buffer_copy_bits(b, input, 13U);
    bit_buffer_set_byte(b, 1U, 0xE7U);
    furi_check(bit_buffer_get_size(b) == 13U && bit_buffer_get_size_bytes(b) == 2U && bit_buffer_get_byte(b, 1U) == 0xE7U);
    bit_buffer_write_bytes(b, out, sizeof(out)); furi_check(out[0] == 0x21U && out[1] == 0xE7U); bit_buffer_free(b);
    return 0;
}
