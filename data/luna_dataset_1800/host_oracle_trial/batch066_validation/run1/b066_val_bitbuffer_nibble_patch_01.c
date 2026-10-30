#include <furi.h>
#include <toolbox/bit_buffer.h>
#include <stdint.h>

static bool patch_field(BitBuffer* buffer, size_t byte_index, uint8_t start_bit, uint8_t width, uint8_t value) {
    if(width == 0U || width > 7U || start_bit + width > 8U) {
        return false;
    }
    const uint16_t value_limit = (uint16_t)1U << width;
    if(value >= value_limit || byte_index >= bit_buffer_get_size_bytes(buffer)) {
        return false;
    }
    const uint8_t field_mask = (uint8_t)(((1U << width) - 1U) << start_bit);
    const uint8_t old_byte = bit_buffer_get_byte(buffer, byte_index);
    const uint8_t new_byte = (uint8_t)((old_byte & (uint8_t)~field_mask) | (uint8_t)(value << start_bit));
    bit_buffer_set_byte(buffer, byte_index, new_byte);
    return true;
}

int32_t b066_val_bitbuffer_nibble_patch_01_app(void* context) {
    (void)context;
    static const uint8_t packet[2] = {0xADU, 0xE6U};
    BitBuffer* buffer = bit_buffer_alloc(sizeof(packet));
    furi_check(buffer != NULL);
    bit_buffer_reset(buffer);
    bit_buffer_copy_bytes(buffer, packet, sizeof(packet));
    furi_check(patch_field(buffer, 0U, 3U, 4U, 3U));
    furi_check(bit_buffer_get_byte(buffer, 0U) == 0x9DU);
    furi_check((bit_buffer_get_byte(buffer, 0U) & 0x07U) == 0x05U);
    furi_check((bit_buffer_get_byte(buffer, 0U) & 0x80U) == 0x80U);
    furi_check(bit_buffer_get_byte(buffer, 1U) == 0xE6U);
    furi_check(!patch_field(buffer, 0U, 3U, 4U, 16U));
    furi_check(bit_buffer_get_byte(buffer, 0U) == 0x9DU);
    furi_check(bit_buffer_get_size(buffer) == 16U);
    bit_buffer_free(buffer);
    return 0;
}
