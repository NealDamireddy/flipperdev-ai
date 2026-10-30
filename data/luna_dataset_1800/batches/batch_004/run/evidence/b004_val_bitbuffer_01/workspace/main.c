#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b004_val_bitbuffer_01_main(void* context) {
    UNUSED(context);
    BitBuffer* b=bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b); bit_buffer_set_size(b,13U); furi_check(bit_buffer_get_size(b)==13U); furi_check(bit_buffer_get_size_bytes(b)==2U); furi_check(bit_buffer_has_partial_byte(b)); bit_buffer_set_size_bytes(b,1U); furi_check(bit_buffer_get_size(b)==8U); furi_check(!bit_buffer_has_partial_byte(b)); bit_buffer_free(b);
    return 0;
}
