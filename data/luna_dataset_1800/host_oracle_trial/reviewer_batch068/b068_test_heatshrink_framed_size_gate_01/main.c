#include <furi.h>
#include <lib/toolbox/compress.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    const uint8_t* data;
    size_t size;
    size_t position;
} FrameReader;

typedef struct {
    uint8_t data[96];
    size_t size;
} StagingWriter;

static int32_t frame_read(void* context, uint8_t* buffer, size_t requested) {
    FrameReader* reader = context;
    if(reader->position >= reader->size) {
        return 0;
    }
    size_t count = reader->size - reader->position;
    if(count > requested) {
        count = requested;
    }
    if(count > 3U) {
        count = 3U;
    }
    memcpy(buffer, reader->data + reader->position, count);
    reader->position += count;
    return (int32_t)count;
}

static int32_t stage_write(void* context, uint8_t* buffer, size_t requested) {
    StagingWriter* writer = context;
    if(requested > sizeof(writer->data) - writer->size) {
        return -1;
    }
    memcpy(writer->data + writer->size, buffer, requested);
    writer->size += requested;
    return (int32_t)requested;
}

static bool decode_framed(
    Compress* compress,
    const uint8_t* frame,
    size_t frame_size,
    uint8_t* published,
    size_t published_capacity,
    size_t* published_size) {
    if(frame_size < 2U) {
        return false;
    }
    const uint16_t declared_size = (uint16_t)(((uint16_t)frame[0] << 8) | frame[1]);
    if(declared_size > published_capacity) {
        return false;
    }
    FrameReader reader = {frame + 2U, frame_size - 2U, 0U};
    StagingWriter staging = {{0U}, 0U};
    if(!compress_decode_streamed(compress, frame_read, &reader, stage_write, &staging)) {
        return false;
    }
    if(staging.size != declared_size) {
        return false;
    }
    memcpy(published, staging.data, staging.size);
    *published_size = staging.size;
    return true;
}

int32_t b068_test_heatshrink_framed_size_gate_01_app(void* context) {
    (void)context;
    static const uint8_t block[16] = {
        0x52U, 0x45U, 0x43U, 0x30U, 0x31U, 0x3AU, 0x41U, 0x42U,
        0x43U, 0x44U, 0x45U, 0x46U, 0x47U, 0x48U, 0x49U, 0x4AU,
    };
    uint8_t payload[64];
    for(size_t i = 0U; i < 4U; i++) {
        memcpy(payload + i * sizeof(block), block, sizeof(block));
    }
    uint8_t encoded[512] = {0U};
    size_t encoded_size = 0U;
    Compress* compress = compress_alloc(CompressTypeHeatshrink, &compress_config_heatshrink_default);
    furi_check(compress != NULL);
    furi_check(compress_encode(compress, payload, sizeof(payload), encoded, sizeof(encoded), &encoded_size));
    furi_check(encoded_size > 4U && encoded[0] == 1U);
    uint8_t frame[514] = {0U};
    frame[0] = 0U;
    frame[1] = (uint8_t)sizeof(payload);
    memcpy(frame + 2U, encoded + 4U, encoded_size - 4U);
    const size_t frame_size = encoded_size - 2U;
    uint8_t published[96];
    memset(published, 0xEE, sizeof(published));
    size_t published_size = 99U;
    furi_check(decode_framed(compress, frame, frame_size, published, sizeof(published), &published_size));
    furi_check(published_size == sizeof(payload));
    furi_check(memcmp(published, payload, sizeof(payload)) == 0);
    uint8_t snapshot[96];
    memcpy(snapshot, published, sizeof(snapshot));
    frame[1] = (uint8_t)(sizeof(payload) + 1U);
    furi_check(!decode_framed(compress, frame, frame_size, published, sizeof(published), &published_size));
    furi_check(published_size == sizeof(payload));
    furi_check(memcmp(published, snapshot, sizeof(snapshot)) == 0);
    frame[0] = 0U;
    frame[1] = 97U;
    furi_check(!decode_framed(compress, frame, frame_size, published, sizeof(published), &published_size));
    furi_check(published_size == sizeof(payload));
    furi_check(memcmp(published, snapshot, sizeof(snapshot)) == 0);
    compress_free(compress);
    return 0;
}
