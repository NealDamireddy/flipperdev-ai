#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>

typedef struct {
    const uint8_t* data;
    size_t size;
    size_t position;
} Reader;

typedef struct {
    uint8_t data[320];
    size_t size;
    bool short_once;
} Writer;

static int32_t read_stream(void* context, uint8_t* output, size_t requested) {
    Reader* reader = context;
    size_t remaining = reader->size - reader->position;
    size_t count = remaining < requested ? remaining : requested;
    if(count == 0U) return 0;
    memcpy(output, reader->data + reader->position, count);
    reader->position += count;
    return (int32_t)count;
}

static int32_t write_short_once(void* context, uint8_t* input, size_t requested) {
    Writer* writer = context;
    if(requested > sizeof(writer->data) - writer->size) return -1;
    size_t accepted = requested;
    if(requested > 0U && !writer->short_once) {
        writer->short_once = true;
        accepted = requested - 1U;
    }
    memcpy(writer->data + writer->size, input, accepted);
    writer->size += accepted;
    return (int32_t)accepted;
}

static int32_t write_all(void* context, uint8_t* input, size_t requested) {
    Writer* writer = context;
    if(requested > sizeof(writer->data) - writer->size) return -1;
    memcpy(writer->data + writer->size, input, requested);
    writer->size += requested;
    return (int32_t)requested;
}

int32_t b053_test_hs_stream_retry_atomic_01_app(void* context) {
    UNUSED(context);
    uint8_t payload[256];
    const uint8_t pattern[16] = {0x54U, 0x58U, 0x4EU, 0x31U, 0x00U, 0x01U, 0x10U, 0x20U, 0x30U, 0x40U, 0x55U, 0xAAU, 0xFEU, 0xEFU, 0x12U, 0x34U};
    for(size_t i = 0U; i < sizeof(payload); ++i) payload[i] = pattern[i % sizeof(pattern)];
    uint8_t encoded[512] = {0U};
    size_t encoded_size = 0U;
    Compress* compressor = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compressor);
    furi_check(compress_encode(compressor, payload, sizeof(payload), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    Reader reader = {.data = encoded + 4U, .size = encoded_size - 4U, .position = 0U};
    Writer failed_stage = {.size = 0U, .short_once = false};
    uint8_t published[256];
    memset(published, 0xA7, sizeof(published));
    const bool first_complete = compress_decode_streamed(
        compressor, read_stream, &reader, write_short_once, &failed_stage);
    furi_check(!first_complete);
    furi_check(failed_stage.short_once && failed_stage.size < sizeof(payload));
    for(size_t i = 0U; i < sizeof(published); ++i) furi_check(published[i] == 0xA7U);
    reader.position = 0U;
    Writer retry_stage = {.size = 0U, .short_once = false};
    const bool retry_complete = compress_decode_streamed(
        compressor, read_stream, &reader, write_all, &retry_stage);
    furi_check(retry_complete);
    furi_check(retry_stage.size == sizeof(payload));
    furi_check(memcmp(retry_stage.data, payload, sizeof(payload)) == 0);
    memcpy(published, retry_stage.data, retry_stage.size);
    furi_check(memcmp(published, payload, sizeof(payload)) == 0);
    compress_free(compressor);
    return 0;
}
