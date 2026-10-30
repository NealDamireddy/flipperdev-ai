#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_01_main(void* context) {
    UNUSED(context);
    BitBuffer* b=bit_buffer_alloc(1U); furi_check(b); bit_buffer_reset(b); bit_buffer_append_bit(b,true); bit_buffer_append_bit(b,false); bit_buffer_append_bit(b,true); furi_check(bit_buffer_get_size(b)==3U); furi_check(bit_buffer_get_size_bytes(b)==1U); furi_check(bit_buffer_has_partial_byte(b)); furi_check(bit_buffer_get_byte(b,0U)==0x05U); bit_buffer_free(b);
    return 0;
}
