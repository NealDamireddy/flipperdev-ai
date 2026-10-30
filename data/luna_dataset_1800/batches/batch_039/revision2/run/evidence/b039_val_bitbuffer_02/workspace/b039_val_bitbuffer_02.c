#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>

int32_t b039_val_bitbuffer_02_app(void* context) {
    UNUSED(context);
    static const uint8_t storage[4] = {0xB5U,0x6AU,0xC3U,0x35U};
    BitBuffer* buffer = bit_buffer_alloc(sizeof(storage));
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_copy_bits(buffer, storage, 27U);
    furi_check(bit_buffer_get_size(buffer) == 27U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 4U);
    furi_check(bit_buffer_has_partial_byte(buffer));
    furi_check((bit_buffer_get_byte_from_bit(buffer, 0U) & 0x07U) == 5U);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 3U) == 0x56U);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 11U) == 0x6DU);
    furi_check(bit_buffer_get_byte_from_bit(buffer, 19U) == 0xB8U);
    const uint8_t* stored = bit_buffer_get_data(buffer);
    for(size_t i = 0; i < sizeof(storage); ++i) furi_check(stored[i] == storage[i]);
    bit_buffer_free(buffer);
    return 0;
}