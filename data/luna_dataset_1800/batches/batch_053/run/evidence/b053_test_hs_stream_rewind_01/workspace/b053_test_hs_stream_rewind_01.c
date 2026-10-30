#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>

typedef struct {
    const uint8_t* data;
    size_t size;
    size_t position;
} Reader;

static int32_t read_raw(void* context, uint8_t* output, size_t requested) {
    Reader* reader = context;
    size_t remaining = reader->size - reader->position;
    size_t count = remaining < requested ? remaining : requested;
    if(count == 0U) return 0;
    memcpy(output, reader->data + reader->position, count);
    reader->position += count;
    return (int32_t)count;
}

int32_t b053_test_hs_stream_rewind_01_app(void* context) {
    UNUSED(context);
    uint8_t payload[192];
    const uint8_t pattern[12] = {0x52U, 0x45U, 0x43U, 0x44U, 0x02U, 0x10U, 0x20U, 0x30U, 0xA5U, 0x5AU, 0x7EU, 0x81U};
    for(size_t i = 0U; i < sizeof(payload); ++i) payload[i] = pattern[i % sizeof(pattern)];
    uint8_t encoded[512] = {0U};
    size_t encoded_size = 0U;
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compressor);
    furi_check(compress_encode(compressor, payload, sizeof(payload), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    Reader reader = {.data = encoded + 4U, .size = encoded_size - 4U, .position = 0U};
    CompressStreamDecoder* decoder = compress_stream_decoder_alloc(
        CompressTypeHeatshrink, &compress_config_heatshrink_default, read_raw, &reader);
    furi_check(decoder);
    uint8_t output[64] = {0U};
    furi_check(compress_stream_decoder_read(decoder, output, 29U));
    furi_check(compress_stream_decoder_tell(decoder) == 29U);
    furi_check(memcmp(output, payload, 29U) == 0);
    reader.position = 0U;
    furi_check(compress_stream_decoder_rewind(decoder));
    furi_check(compress_stream_decoder_tell(decoder) == 0U);
    furi_check(compress_stream_decoder_read(decoder, output, 29U));
    furi_check(compress_stream_decoder_tell(decoder) == 29U);
    furi_check(memcmp(output, payload, 29U) == 0);
    furi_check(compress_stream_decoder_read(decoder, output + 29U, 17U));
    furi_check(compress_stream_decoder_tell(decoder) == 46U);
    furi_check(memcmp(output + 29U, payload + 29U, 17U) == 0);
    compress_stream_decoder_free(decoder);
    compress_free(compressor);
    return 0;
}
