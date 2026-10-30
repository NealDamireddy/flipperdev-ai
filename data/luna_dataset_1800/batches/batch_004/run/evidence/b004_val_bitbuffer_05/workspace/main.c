#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b004_val_bitbuffer_05_main(void* context) {
    UNUSED(context);
    BitBuffer* b=bit_buffer_alloc(2U); furi_check(b); bit_buffer_reset(b); bit_buffer_append_byte(b,0xA5U); bit_buffer_append_byte(b,0x3CU); bit_buffer_set_byte_with_parity(b,0U,0xA5U,true); bit_buffer_set_byte_with_parity(b,1U,0x3CU,false); uint8_t out[3]={0U,0U,0U}; size_t written=0U; bit_buffer_write_bytes_with_parity(b,out,sizeof(out),&written); furi_check(written==18U); furi_check(out[0]==0xA5U); furi_check(out[1]==0x79U); furi_check(out[2]==0x00U); bit_buffer_free(b);
    return 0;
}
