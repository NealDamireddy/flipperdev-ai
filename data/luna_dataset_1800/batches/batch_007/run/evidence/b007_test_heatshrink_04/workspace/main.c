#include <furi.h>
#include <lib/toolbox/compress.h>
#include <string.h>

typedef struct { uint8_t* data; size_t size; size_t position; } InputStream;
typedef struct { uint8_t* data; size_t capacity; size_t size; } OutputStream;
static int32_t read_stream(void* context, uint8_t* buffer, size_t size) { InputStream* s = context; size_t n = s->size - s->position; if(n > size) n = size; memcpy(buffer, s->data + s->position, n); s->position += n; return (int32_t)n; }
static int32_t write_stream(void* context, uint8_t* buffer, size_t size) { OutputStream* s = context; if(size > s->capacity - s->size) return -1; memcpy(s->data + s->size, buffer, size); s->size += size; return (int32_t)size; }
int32_t b007_test_heatshrink_04_main(void* context) {
    UNUSED(context);
    Compress* c = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(c);
    uint8_t input[64], encoded[256] = {0}, decoded[64] = {0}; for(size_t i = 0; i < sizeof(input); i++) input[i] = 0x5AU;
    size_t encoded_size = 0U; furi_check(compress_encode(c, input, sizeof(input), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded[0] == 1U && encoded_size > 4U);
    InputStream in = {.data = &encoded[4], .size = encoded_size - 4U, .position = 0U};
    OutputStream out = {.data = decoded, .capacity = sizeof(decoded), .size = 0U};
    furi_check(compress_decode_streamed(c, read_stream, &in, write_stream, &out));
    furi_check(out.size == sizeof(input) && memcmp(input, decoded, sizeof(input)) == 0); compress_free(c);
    return 0;
}
