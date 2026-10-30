#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>
int32_t b041_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    BitBuffer* buffer = bit_buffer_alloc(3U);
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_append_bit(buffer, true);
    bit_buffer_append_bit(buffer, false);
    bit_buffer_append_bit(buffer, true);
    static const uint8_t payload[2] = {0xA6U,0x3CU};
    bit_buffer_append_bytes(buffer, payload, sizeof(payload));
    furi_check(bit_buffer_get_capacity_bytes(buffer) == 3U);
    furi_check(bit_buffer_get_size(buffer) == 19U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 3U);
    furi_check(bit_buffer_has_partial_byte(buffer));
    static const uint8_t expected[3] = {0x05U,0xA6U,0x3CU};
    const uint8_t* data = bit_buffer_get_data(buffer);
    for(size_t i = 0; i < sizeof(expected); ++i) furi_check(data[i] == expected[i]);
    bit_buffer_free(buffer);
    return 0;
}