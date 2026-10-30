#include <furi.h>
#include <lib/toolbox/compress.h>
#include <stdint.h>
#include <string.h>

typedef struct { const uint8_t* data; size_t size; size_t offset; size_t chunk_limit; } Input;
typedef struct { uint8_t bytes[512]; size_t written; size_t first_request; size_t first_accept; bool short_write_seen; } Output;
static int32_t read_chunk(void* context, uint8_t* target, size_t requested) {
    Input* input = context;
    size_t count = input->size - input->offset;
    if(count > requested) count = requested;
    if(count > input->chunk_limit) count = input->chunk_limit;
    if(count == 0U) return 0;
    memcpy(target, input->data + input->offset, count);
    input->offset += count;
    return (int32_t)count;
}
static int32_t accept_short_once(void* context, uint8_t* source, size_t size) {
    Output* output = context;
    if(size > sizeof(output->bytes) - output->written) return -1;
    size_t count = size;
    if(size > 0U && !output->short_write_seen) {
        output->short_write_seen = true;
        output->first_request = size;
        count = size - 1U;
        output->first_accept = count;
    }
    memcpy(output->bytes + output->written, source, count);
    output->written += count;
    return (int32_t)count;
}
int32_t b047_test_heatshrink_short_sink_01_app(void* context) {
    UNUSED(context);
    uint8_t payload[320];
    static const uint8_t record_pattern[16] = {0x52U,0x45U,0x43U,0x44U,0x01U,0x00U,0x7FU,0x80U,0x11U,0x22U,0x33U,0x44U,0xAAU,0x55U,0xFEU,0x10U};
    for(size_t i = 0U; i < sizeof(payload); ++i) payload[i] = record_pattern[i % sizeof(record_pattern)];
    uint8_t encoded[1024] = {0U};
    size_t encoded_size = 0U;
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compressor);
    furi_check(compress_encode(compressor, payload, sizeof(payload), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    Input input = {.data=encoded+4U,.size=encoded_size-4U,.offset=0U,.chunk_limit=7U};
    Output output = {0};
    const bool complete = compress_decode_streamed(compressor, read_chunk, &input, accept_short_once, &output);
    furi_check(!complete);
    furi_check(output.short_write_seen && output.first_request > 0U);
    furi_check(output.first_accept + 1U == output.first_request);
    furi_check(output.written == output.first_accept);
    compress_free(compressor);
    return 0;
}
