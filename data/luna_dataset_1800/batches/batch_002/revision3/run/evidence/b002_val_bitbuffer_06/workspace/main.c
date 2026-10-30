#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b002_val_bitbuffer_06_main(void* context) {
    UNUSED(context);
    BitBuffer* b=bit_buffer_alloc(1U); furi_check(b); bit_buffer_reset(b); bit_buffer_append_byte(b,0xA6U); bit_buffer_set_byte_with_parity(b,0U,0xA6U,true); uint8_t out[2]={0U,0U}; size_t written=0U; bit_buffer_write_bytes_with_parity(b,out,sizeof(out),&written); furi_check(written==9U); furi_check(out[0]==0xA6U); furi_check((out[1]&1U)==1U); bit_buffer_free(b);
    return 0;
}
