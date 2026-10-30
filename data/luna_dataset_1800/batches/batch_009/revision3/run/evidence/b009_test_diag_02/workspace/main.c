#include <furi.h>
#include <lib/toolbox/compress.h>
#include <lib/toolbox/version.h>
#include <string.h>

typedef struct { uint8_t* data; size_t size; size_t pos; } Reader;
typedef struct { uint8_t* data; size_t cap; size_t size; } Writer;
static int32_t diag_read(void* context, uint8_t* out, size_t n) { Reader* r = context; size_t left = r->size - r->pos; if(n > left) n = left; memcpy(out, r->data + r->pos, n); r->pos += n; return (int32_t)n; }
static int32_t diag_write(void* context, uint8_t* in, size_t n) { Writer* w = context; if(n > w->cap - w->size) return -1; memcpy(w->data + w->size, in, n); w->size += n; return (int32_t)n; }
int32_t b009_test_diag_02_main(void* context) {
    UNUSED(context);
    const Version* v = version_get(); furi_check(v); const char* a = version_get_version(v); const char* b = version_get_githash(v); furi_check(a && b);
    uint8_t record[256] = {0}, input[2048] = {0}; size_t record_size = 0U;
    size_t na = strlen(a) + 1U, nb = strlen(b) + 1U; furi_check(na + nb <= sizeof(record)); memcpy(record, a, na); record_size = na; memcpy(record + record_size, b, nb); record_size += nb;
    for(size_t i = 0; i < 8U; i++) {
        memcpy(input + i * record_size, record, record_size);
    }
    size_t input_size = record_size * 8U;
    uint8_t encoded[4096] = {0}, decoded[2048] = {0}; size_t encoded_size = 0U;
    Compress* c = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(c);
    furi_check(compress_encode(c, input, input_size, encoded, sizeof(encoded), &encoded_size)); furi_check(encoded[0] == 1U && encoded_size > 4U);
    Reader reader = {.data = encoded + 4U, .size = encoded_size - 4U, .pos = 0U}; Writer writer = {.data = decoded, .cap = sizeof(decoded), .size = 0U};
    furi_check(compress_decode_streamed(c, diag_read, &reader, diag_write, &writer));
    furi_check(writer.size == input_size && memcmp(input, decoded, input_size) == 0); compress_free(c);
    return 0;
}
