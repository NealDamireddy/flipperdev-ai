#include <furi.h>
#include <lib/toolbox/compress.h>
#include <stdint.h>
#include <string.h>

static bool decode_to_published(
    Compress* compress,
    const uint8_t* encoded,
    size_t encoded_size,
    size_t output_capacity,
    uint8_t* published,
    size_t expected_size,
    size_t* published_size) {
    uint8_t staging[64] = {0U};
    size_t decoded_size = 0U;
    if(!compress_decode(compress, (uint8_t*)encoded, encoded_size, staging, output_capacity, &decoded_size)) {
        return false;
    }
    if(decoded_size != expected_size) {
        return false;
    }
    memcpy(published, staging, decoded_size);
    *published_size = decoded_size;
    return true;
}

int32_t b068_test_heatshrink_buffered_capacity_gate_01_app(void* context) {
    (void)context;
    static const uint8_t block[16] = {
        0x52U, 0x45U, 0x43U, 0x30U, 0x31U, 0x3AU, 0x41U, 0x42U,
        0x43U, 0x44U, 0x45U, 0x46U, 0x47U, 0x48U, 0x49U, 0x4AU,
    };
    uint8_t payload[64];
    for(size_t i = 0U; i < 4U; i++) {
        memcpy(payload + i * sizeof(block), block, sizeof(block));
    }
    Compress* compress = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compress != NULL);
    uint8_t encoded[512] = {0U};
    size_t encoded_size = 0U;
    furi_check(compress_encode(compress, payload, sizeof(payload), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded_size > 4U && encoded[0] == 1U);
    uint8_t published[64];
    memset(published, 0xE7, sizeof(published));
    size_t published_size = 91U;
    furi_check(decode_to_published(compress, encoded, encoded_size, sizeof(payload), published, sizeof(payload), &published_size));
    furi_check(published_size == sizeof(payload));
    furi_check(memcmp(published, payload, sizeof(payload)) == 0);
    uint8_t snapshot[64];
    memcpy(snapshot, published, sizeof(snapshot));
    furi_check(!decode_to_published(compress, encoded, encoded_size, sizeof(payload) - 1U, published, sizeof(payload), &published_size));
    furi_check(published_size == sizeof(payload));
    furi_check(memcmp(published, snapshot, sizeof(snapshot)) == 0);
    compress_free(compress);
    return 0;
}
