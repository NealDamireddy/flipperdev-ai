#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>


int32_t b007_test_heatshrink_02_main(void* context) {
    UNUSED(context);
    Compress* c = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(c);
    uint8_t input[3] = {0x00U, 0x11U, 0x22U}, encoded[32] = {0}; size_t encoded_size = 0U;
    furi_check(compress_encode(c, input, sizeof(input), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 0U && encoded_size == sizeof(input) + 1U); compress_free(c);
    return 0;
}
