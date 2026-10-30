#include <furi.h>
#include <lib/toolbox/compress.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    const uint8_t* data;
    size_t size;
    size_t offset;
} Input;

typedef struct {
    uint8_t bytes[512];
    size_t size;
} Output;

static int32_t read_all(void* context, uint8_t* target, size_t requested) {
    Input* input = context;
    size_t count = input->size - input->offset;
    if(count > requested) count = requested;
    if(count == 0U) return 0;
    memcpy(target, input->data + input->offset, count);
    input->offset += count;
    return (int32_t)count;
}

static int32_t write_all(void* context, uint8_t* source, size_t requested) {
    Output* output = context;
    if(requested > sizeof(output->bytes) - output->size) return -1;
    memcpy(output->bytes + output->size, source, requested);
    output->size += requested;
    return (int32_t)requested;
}

int main(void) {
    uint8_t expected[320];
    static const uint8_t pattern[16] = {0x52U, 0x45U, 0x43U, 0x44U, 0x01U, 0x00U, 0x7FU, 0x80U, 0x11U, 0x22U, 0x33U, 0x44U, 0xAAU, 0x55U, 0xFEU, 0x10U};
    for(size_t i = 0U; i < sizeof(expected); ++i) expected[i] = pattern[i % sizeof(pattern)];
    uint8_t encoded[1024] = {0U};
    size_t encoded_size = 0U;
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compressor);
    furi_check(compress_encode(compressor, expected, sizeof(expected), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U);
    furi_check(encoded_size > 4U);
    Input input = {.data = encoded + 4U, .size = encoded_size - 4U, .offset = 0U};
    Output output = {0};
    const bool complete = compress_decode_streamed(compressor, read_all, &input, write_all, &output);
    furi_check(complete);
    furi_check(output.size == sizeof(expected));
    furi_check(memcmp(output.bytes, expected, sizeof(expected)) == 0);
    compress_free(compressor);
    return 0;
}
