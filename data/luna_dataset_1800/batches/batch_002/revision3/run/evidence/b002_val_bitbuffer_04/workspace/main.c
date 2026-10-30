#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_04_main(void* context) {
    UNUSED(context);
    const uint8_t src[2]={0x96U,0x3CU}; BitBuffer* b=bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b); bit_buffer_copy_bytes(b,src,2U); furi_check(bit_buffer_get_byte_from_bit(b,3U)==0x92U); bit_buffer_free(b);
    return 0;
}
