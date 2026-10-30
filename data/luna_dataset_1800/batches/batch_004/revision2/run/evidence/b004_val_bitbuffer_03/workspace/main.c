#include <furi.h>
#include <lib/toolbox/bit_buffer.h>

int32_t b004_val_bitbuffer_03_main(void* context) {
    UNUSED(context);
    const uint8_t src[3]={0x71U,0x82U,0x93U}; BitBuffer* from=bit_buffer_alloc(3U); BitBuffer* to=bit_buffer_alloc(2U); furi_check(from && to); bit_buffer_reset(from); bit_buffer_reset(to); bit_buffer_copy_bytes(from,src,3U); bit_buffer_copy_right(to,from,1U); furi_check(bit_buffer_get_size(to)==16U); furi_check(bit_buffer_get_byte(to,0U)==0x82U); furi_check(bit_buffer_get_byte(to,1U)==0x93U); bit_buffer_free(to); bit_buffer_free(from);
    return 0;
}
