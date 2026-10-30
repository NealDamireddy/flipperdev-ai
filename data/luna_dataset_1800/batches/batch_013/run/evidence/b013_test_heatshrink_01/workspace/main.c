#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>

typedef struct { const uint8_t* data; size_t size; size_t pos; size_t max_chunk; } Reader;
static int32_t source_read(void* context, uint8_t* out, size_t requested) {
    Reader* r = context;
    size_t n = r->size - r->pos;
    if(n > requested) n = requested;
    if(n > r->max_chunk) n = r->max_chunk;
    if(n == 0U) return 0;
    memcpy(out, r->data + r->pos, n);
    r->pos += n;
    return (int32_t)n;
}

int32_t b013_test_heatshrink_01_main(void* context) {
    UNUSED(context);
    uint8_t input[400], encoded[1024] = {0}, output[102] = {0};
    const uint8_t pattern[8] = {0x52U, 0x45U, 0x43U, 0x44U, 0x11U, 0x22U, 0x33U, 0x44U};
    for(size_t i = 0; i < sizeof(input); i++) input[i] = pattern[i % sizeof(pattern)];
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(compressor);
    size_t encoded_size = 0U;
    furi_check(compress_encode(compressor, input, sizeof(input), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    Reader reader = {.data=encoded + 4U, .size=encoded_size - 4U, .pos=0U, .max_chunk=3U};
    CompressStreamDecoder* decoder = compress_stream_decoder_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default, source_read, &reader); furi_check(decoder);
    furi_check(compress_stream_decoder_read(decoder, output, 23U));
    furi_check(compress_stream_decoder_tell(decoder) == 23U && memcmp(output, input, 23U) == 0);
    furi_check(compress_stream_decoder_read(decoder, output + 23U, 31U));
    furi_check(compress_stream_decoder_tell(decoder) == 54U && memcmp(output + 23U, input + 23U, 31U) == 0);
    furi_check(compress_stream_decoder_read(decoder, output + 54U, 48U));
    furi_check(compress_stream_decoder_tell(decoder) == sizeof(output) && memcmp(output + 54U, input + 54U, 48U) == 0);
    compress_stream_decoder_free(decoder); compress_free(compressor);
    return 0;
}
