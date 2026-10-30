#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_05_main(void* context) {
    UNUSED(context);
    const uint8_t src[3]={0x12U,0x34U,0x56U}; uint8_t out[1]={0U}; BitBuffer* b=bit_buffer_alloc(3U); furi_check(b); bit_buffer_reset(b); bit_buffer_copy_bytes(b,src,3U); furi_check(bit_buffer_starts_with_byte(b,0x12U)); bit_buffer_write_bytes_mid(b,out,1U,1U); furi_check(out[0]==0x34U); bit_buffer_free(b);
    return 0;
}
