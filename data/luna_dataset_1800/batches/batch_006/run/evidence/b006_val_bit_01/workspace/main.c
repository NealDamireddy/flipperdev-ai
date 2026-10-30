#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b006_val_bit_01_main(void* context) {
    UNUSED(context);
    const uint8_t packed[3] = {0xA5U, 0x79U, 0x00U};
    BitBuffer* b = bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b);
    bit_buffer_copy_bytes_with_parity(b, packed, 18U);
    furi_check(bit_buffer_get_size(b) == 16U);
    furi_check(bit_buffer_get_byte(b, 0U) == 0xA5U && bit_buffer_get_byte(b, 1U) == 0x3CU);
    const uint8_t* parity = bit_buffer_get_parity(b);
    furi_check((parity[0] & 0x03U) == 0x01U); bit_buffer_free(b);
    return 0;
}
