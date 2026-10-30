#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_03_main(void* context) {
    UNUSED(context);
    const uint8_t src[1]={0xD6U}; BitBuffer* b=bit_buffer_alloc(1U); furi_check(b); bit_buffer_reset(b); bit_buffer_copy_bits(b,src,5U); furi_check(bit_buffer_get_size(b)==5U); furi_check(bit_buffer_get_size_bytes(b)==1U); furi_check(bit_buffer_has_partial_byte(b)); furi_check(bit_buffer_get_byte(b,0U)==0xD6U); bit_buffer_free(b);
    return 0;
}
