#include <furi.h>
#include <toolbox/compress.h>
#include <string.h>

int32_t baseline_app(void* context) {
    (void)context;

    // Allocate compressor with default configuration
    Compress* compressor = compress_alloc(&compress_config_heatshrink_default);
    if (!compressor) {
        return -1;
    }

    // Create a 64-byte repeated payload
    uint8_t input[64];
    for (int i = 0; i < 64; i++) {
        input[i] = 0xAB;
    }

    // Encode into a generously sized buffer
    uint8_t compressed[256];
    size_t compressed_size = 0;
    if (!compress_encode(compressor, input, sizeof(input), compressed, sizeof(compressed), &compressed_size)) {
        compress_free(compressor);
        return -1;
    }

    // Decode the produced header-bearing stream into another large buffer
    uint8_t decoded[256];
    size_t decoded_size = 0;
    if (!compress_decode(compressor, compressed, compressed_size, decoded, sizeof(decoded), &decoded_size)) {
        compress_free(compressor);
        return -1;
    }

    // Verify reported lengths and byte-for-byte equality
    if (decoded_size != sizeof(input)) {
        compress_free(compressor);
        return -1;
    }

    if (memcmp(input, decoded, decoded_size) != 0) {
        compress_free(compressor);
        return -1;
    }

    // Free the compressor
    compress_free(compressor);

    return 0;
}
