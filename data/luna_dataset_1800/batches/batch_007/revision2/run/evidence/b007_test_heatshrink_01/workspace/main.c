#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>


int32_t b007_test_heatshrink_01_main(void* context) {
    UNUSED(context);
    Compress* c = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(c);
    uint8_t input[64], encoded[256] = {0}, decoded[128] = {0}; for(size_t i = 0; i < sizeof(input); i++) input[i] = 0x41U;
    size_t encoded_size = 0U, decoded_size = 0U;
    furi_check(compress_encode(c, input, sizeof(input), encoded, sizeof(encoded), &encoded_size));
    furi_check(compress_decode(c, encoded, encoded_size, decoded, sizeof(decoded), &decoded_size));
    furi_check(decoded_size == sizeof(input) && memcmp(input, decoded, sizeof(input)) == 0); compress_free(c);
    return 0;
}
