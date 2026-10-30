#include <furi.h>
#include <toolbox/bit_buffer.h>
#include <stdint.h>

typedef struct {
    uint8_t length;
    uint8_t payload[4];
} Packet;

static bool read_field(const BitBuffer* bits, size_t start, uint8_t width, uint8_t* value) {
    const size_t logical_size = bit_buffer_get_size(bits);
    if(width == 0U || width > 8U || start > logical_size || width > logical_size - start) {
        return false;
    }
    const uint8_t mask = width == 8U ? 0xFFU : (uint8_t)((1U << width) - 1U);
    *value = bit_buffer_get_byte_from_bit(bits, start) & mask;
    return true;
}

static bool decode(const BitBuffer* bits, Packet* output) {
    uint8_t tag = 0U;
    uint8_t length = 0U;
    if(!read_field(bits, 0U, 5U, &tag) || !read_field(bits, 5U, 3U, &length)) {
        return false;
    }
    if(tag != 0x15U || length > sizeof(output->payload)) {
        return false;
    }
    const size_t payload_bits = (size_t)length * 8U;
    if(bit_buffer_get_size(bits) < 8U || bit_buffer_get_size(bits) - 8U < payload_bits) {
        return false;
    }
    Packet staged = {0U, {0U, 0U, 0U, 0U}};
    staged.length = length;
    for(size_t i = 0U; i < length; i++) {
        if(!read_field(bits, 8U + i * 8U, 8U, &staged.payload[i])) {
            return false;
        }
    }
    *output = staged;
    return true;
}

int32_t b066_val_bitbuffer_tagged_packet_atomic_01_app(void* context) {
    (void)context;
    static const uint8_t valid_frame[4] = {0x75U, 0x31U, 0xA2U, 0x5CU};
    static const uint8_t truncated_frame[4] = {0x95U, 0x31U, 0xA2U, 0x5CU};
    BitBuffer* bits = bit_buffer_alloc(5U);
    furi_check(bits != NULL);
    bit_buffer_reset(bits);
    bit_buffer_copy_bits(bits, truncated_frame, 32U);
    Packet published = {2U, {0xEEU, 0xDDU, 0U, 0U}};
    furi_check(!decode(bits, &published));
    furi_check(published.length == 2U && published.payload[0] == 0xEEU && published.payload[1] == 0xDDU);
    bit_buffer_reset(bits);
    bit_buffer_copy_bits(bits, valid_frame, 32U);
    furi_check(decode(bits, &published));
    furi_check(published.length == 3U);
    furi_check(published.payload[0] == 0x31U && published.payload[1] == 0xA2U && published.payload[2] == 0x5CU);
    bit_buffer_free(bits);
    return 0;
}
