#include <furi.h>
#include <lib/toolbox/bit_buffer.h>
#include <stdint.h>

int32_t b039_val_bitbuffer_01_app(void* context) {
    UNUSED(context);
    static const uint8_t wire[11] = {0x13U,0x4DU,0x71U,0x0DU,0x7FU,0x44U,0x50U,0x4EU,0x68U,0x6BU,0x01U};
    static const uint8_t payload[9] = {0x13U,0xA6U,0x5CU,0xE1U,0x47U,0x82U,0x39U,0xD0U,0x6BU};
    static const bool parity_expected[9] = {true,false,true,true,false,false,true,false,true};
    BitBuffer* buffer = bit_buffer_alloc(9U);
    furi_check(buffer);
    bit_buffer_reset(buffer);
    bit_buffer_copy_bytes_with_parity(buffer, wire, 81U);
    furi_check(bit_buffer_get_size(buffer) == 72U);
    furi_check(bit_buffer_get_size_bytes(buffer) == 9U);
    const uint8_t* parity = bit_buffer_get_parity(buffer);
    for(size_t i = 0; i < 9U; ++i) {
        furi_check(bit_buffer_get_byte(buffer, i) == payload[i]);
        const bool found = (parity[i / 8U] & (1U << (i % 8U))) != 0U;
        furi_check(found == parity_expected[i]);
    }
    uint8_t encoded[11] = {0};
    size_t bits_written = 0;
    bit_buffer_write_bytes_with_parity(buffer, encoded, sizeof(encoded), &bits_written);
    furi_check(bits_written == 81U);
    for(size_t i = 0; i < sizeof(wire); ++i) furi_check(encoded[i] == wire[i]);
    bit_buffer_free(buffer);
    return 0;
}