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

int32_t b013_test_heatshrink_02_main(void* context) {
    UNUSED(context);
    uint8_t input[512], encoded[1200] = {0}, head[17] = {0}, tail[16] = {0};
    const uint8_t pattern[6] = {0xA1U, 0xB2U, 0xC3U, 0xD4U, 0xE5U, 0xF6U};
    for(size_t i = 0; i < sizeof(input); i++) input[i] = pattern[i % sizeof(pattern)];
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(compressor);
    size_t encoded_size = 0U;
    furi_check(compress_encode(compressor, input, sizeof(input), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    Reader reader = {.data=encoded + 4U, .size=encoded_size - 4U, .pos=0U, .max_chunk=128U};
    CompressStreamDecoder* decoder = compress_stream_decoder_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default, source_read, &reader); furi_check(decoder);
    furi_check(compress_stream_decoder_read(decoder, head, sizeof(head)));
    furi_check(compress_stream_decoder_tell(decoder) == 17U && memcmp(head, input, sizeof(head)) == 0);
    furi_check(compress_stream_decoder_seek(decoder, 400U));
    furi_check(compress_stream_decoder_tell(decoder) == 400U);
    furi_check(compress_stream_decoder_read(decoder, tail, sizeof(tail)));
    furi_check(compress_stream_decoder_tell(decoder) == 416U && memcmp(tail, input + 400U, sizeof(tail)) == 0);
    compress_stream_decoder_free(decoder); compress_free(compressor);
    return 0;
}
