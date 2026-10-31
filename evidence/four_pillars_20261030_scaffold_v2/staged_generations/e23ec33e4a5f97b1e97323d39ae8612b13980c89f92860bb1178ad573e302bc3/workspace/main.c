#include <furi.h>
#include <lib/heatshrink/heatshrink.h>
#include <string.h>

#define PAYLOAD_SIZE 64
#define ENCODE_BUF_SIZE 256
#define DECODE_BUF_SIZE 256

int32_t baseline_app(void* context) {
    (void)context;

    // Prepare payload: 64 bytes of repeated pattern
    uint8_t payload[PAYLOAD_SIZE];
    for (int i = 0; i < PAYLOAD_SIZE; i++) {
        payload[i] = (uint8_t)(i % 256);
    }

    // Allocate Heatshrink compressor with default configuration
    heatshrink_compressor_t* compressor = heatshrink_compressor_alloc(
        HEATSHRINK_DEFAULT_CONFIG,
        0 // default window size
    );
    if (!compressor) {
        furi_crash("Failed to allocate compressor");
    }

    // Encode payload
    uint8_t encoded_buf[ENCODE_BUF_SIZE];
    size_t encoded_len = 0;
    size_t input_pos = 0;
    size_t output_pos = 0;

    // Feed all input
    while (input_pos < PAYLOAD_SIZE) {
        size_t consumed = 0;
        size_t produced = 0;
        heatshrink_encode(
            compressor,
            &payload[input_pos],
            PAYLOAD_SIZE - input_pos,
            &consumed,
            &encoded_buf[output_pos],
            ENCODE_BUF_SIZE - output_pos,
            &produced
        );
        input_pos += consumed;
        output_pos += produced;
    }

    // Finish encoding
    size_t consumed = 0;
    size_t produced = 0;
    heatshrink_encode(
        compressor,
        NULL,
        0,
        &consumed,
        &encoded_buf[output_pos],
        ENCODE_BUF_SIZE - output_pos,
        &produced
    );
    output_pos += produced;
    encoded_len = output_pos;

    // Verify encoded length is reasonable
    if (encoded_len == 0 || encoded_len > ENCODE_BUF_SIZE) {
        furi_crash("Invalid encoded length");
    }

    // Decode the encoded stream
    uint8_t decoded_buf[DECODE_BUF_SIZE];
    size_t decoded_len = 0;
    size_t decode_input_pos = 0;
    size_t decode_output_pos = 0;

    // Allocate decoder
    heatshrink_decoder_t* decoder = heatshrink_decoder_alloc(
        HEATSHRINK_DEFAULT_CONFIG,
        0
    );
    if (!decoder) {
        heatshrink_compressor_free(compressor);
        furi_crash("Failed to allocate decoder");
    }

    // Feed encoded data to decoder
    while (decode_input_pos < encoded_len) {
        size_t d_consumed = 0;
        size_t d_produced = 0;
        heatshrink_decode(
            decoder,
            &encoded_buf[decode_input_pos],
            encoded_len - decode_input_pos,
            &d_consumed,
            &decoded_buf[decode_output_pos],
            DECODE_BUF_SIZE - decode_output_pos,
            &d_produced
        );
        decode_input_pos += d_consumed;
        decode_output_pos += d_produced;
    }

    // Finish decoding
    size_t d_consumed = 0;
    size_t d_produced = 0;
    heatshrink_decode(
        decoder,
        NULL,
        0,
        &d_consumed,
        &decoded_buf[decode_output_pos],
        DECODE_BUF_SIZE - decode_output_pos,
        &d_produced
    );
    decode_output_pos += d_produced;
    decoded_len = decode_output_pos;

    // Verify decoded length matches original
    if (decoded_len != PAYLOAD_SIZE) {
        heatshrink_decoder_free(decoder);
        heatshrink_compressor_free(compressor);
        furi_crash("Decoded length mismatch");
    }

    // Verify byte-for-byte equality
    if (memcmp(payload, decoded_buf, PAYLOAD_SIZE) != 0) {
        heatshrink_decoder_free(decoder);
        heatshrink_compressor_free(compressor);
        furi_crash("Decoded data mismatch");
    }

    // Free resources
    heatshrink_decoder_free(decoder);
    heatshrink_compressor_free(compressor);

    return 0;
}
