#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_02_main(void* context) {
    UNUSED(context);
    BitBuffer* b=bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b); bit_buffer_append_byte(b,0xA5U); bit_buffer_append_bit(b,true); furi_check(bit_buffer_get_size(b)==9U); furi_check(bit_buffer_get_size_bytes(b)==2U); furi_check(bit_buffer_has_partial_byte(b)); furi_check(bit_buffer_get_byte(b,0U)==0xA5U); furi_check(bit_buffer_get_byte(b,1U)==0x01U); bit_buffer_free(b);
    return 0;
}
