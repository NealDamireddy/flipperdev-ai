#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b004_val_bitbuffer_04_main(void* context) {
    UNUSED(context);
    const uint8_t left[2]={0xA1U,0xB2U},right[2]={0xC3U,0xD4U}; BitBuffer* dst=bit_buffer_alloc(4U); BitBuffer* src=bit_buffer_alloc(2U); furi_check(dst && src); bit_buffer_reset(dst); bit_buffer_reset(src); bit_buffer_copy_bytes(dst,left,2U); bit_buffer_copy_bytes(src,right,2U); bit_buffer_append(dst,src); furi_check(bit_buffer_get_size(dst)==32U); furi_check(bit_buffer_get_byte(dst,0U)==0xA1U); furi_check(bit_buffer_get_byte(dst,1U)==0xB2U); furi_check(bit_buffer_get_byte(dst,2U)==0xC3U); furi_check(bit_buffer_get_byte(dst,3U)==0xD4U); bit_buffer_free(src); bit_buffer_free(dst);
    return 0;
}
