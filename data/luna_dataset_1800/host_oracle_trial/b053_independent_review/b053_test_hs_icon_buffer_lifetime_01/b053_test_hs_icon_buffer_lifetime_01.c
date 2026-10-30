#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>

int32_t b053_test_hs_icon_buffer_lifetime_01_app(void* context) {
    UNUSED(context);
    uint8_t first[160];
    uint8_t second[160];
    for(size_t i = 0U; i < sizeof(first); ++i) {
        first[i] = (uint8_t)(0x41U + (i % 3U));
        second[i] = (uint8_t)(0x91U + (i % 5U));
    }
    uint8_t first_encoded[384] = {0U};
    uint8_t second_encoded[384] = {0U};
    size_t first_size = 0U;
    size_t second_size = 0U;
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compressor);
    furi_check(compress_encode(compressor, first, sizeof(first), first_encoded, sizeof(first_encoded), &first_size));
    furi_check(compress_encode(compressor, second, sizeof(second), second_encoded, sizeof(second_encoded), &second_size));
    furi_check(first_encoded[0] == 1U && first_size > 4U);
    furi_check(second_encoded[0] == 1U && second_size > 4U);
    CompressIcon* icon_decoder = compress_icon_alloc(sizeof(first));
    furi_check(icon_decoder);
    uint8_t* decoded = NULL;
    uint8_t retained_first[160];
    compress_icon_decode(icon_decoder, first_encoded, &decoded);
    furi_check(memcmp(decoded, first, sizeof(first)) == 0);
    memcpy(retained_first, decoded, sizeof(retained_first));
    compress_icon_decode(icon_decoder, second_encoded, &decoded);
    furi_check(memcmp(retained_first, first, sizeof(first)) == 0);
    furi_check(memcmp(decoded, second, sizeof(second)) == 0);
    compress_icon_free(icon_decoder);
    compress_free(compressor);
    return 0;
}
