#include <furi.h>
#include <lib/toolbox/compress.h>
#include <lib/toolbox/version.h>
#include <string.h>


int32_t b009_test_diag_01_main(void* context) {
    UNUSED(context);
    const Version* v = version_get(); furi_check(v); const char* fields[] = {version_get_version(v), version_get_githash(v), version_get_gitbranch(v)};
    uint8_t input[512] = {0}, encoded[1024] = {0}, decoded[512] = {0}; size_t input_size = 0U;
    for(size_t i = 0; i < 3U; i++) { furi_check(fields[i]); size_t n = strlen(fields[i]) + 1U; furi_check(input_size + n <= sizeof(input)); memcpy(&input[input_size], fields[i], n); input_size += n; }
    Compress* c = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default); furi_check(c); size_t encoded_size = 0U, decoded_size = 0U;
    furi_check(compress_encode(c, input, input_size, encoded, sizeof(encoded), &encoded_size));
    furi_check(compress_decode(c, encoded, encoded_size, decoded, sizeof(decoded), &decoded_size));
    furi_check(decoded_size == input_size && memcmp(input, decoded, input_size) == 0); compress_free(c);
    return 0;
}
