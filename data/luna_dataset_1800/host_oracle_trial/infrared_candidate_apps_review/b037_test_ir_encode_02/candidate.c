#include <infrared.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct { bool level; uint32_t duration; } Timing;

static void append(Timing* trace, size_t* count, bool level, uint32_t duration) {
    if(*count >= 80U) return;
    trace[*count].level = level;
    trace[*count].duration = duration;
    ++*count;
}

/* Independent NEC pulse-distance fixture based on the published format. */
static size_t build_nec_trace(Timing* trace, bool include_gap) {
    static const uint8_t bytes[4] = {0x10U, 0xEFU, 0x5AU, 0xA5U};
    size_t count = 0;
    append(trace, &count, false, 110000U);
    append(trace, &count, true, 9000U);
    append(trace, &count, false, 4500U);
    for(size_t byte = 0; byte < 4U; ++byte) {
        for(size_t bit = 0; bit < 8U; ++bit) {
            const bool value = ((bytes[byte] >> bit) & 1U) != 0U;
            append(trace, &count, true, 560U);
            append(trace, &count, false, value ? 1690U : 560U);
        }
    }
    append(trace, &count, true, 560U);
    if(include_gap) append(trace, &count, false, 110000U);
    return count;
}

/* Independent SIRC fixture: 7 command bits followed by 5 address bits, LSB first. */
static size_t build_sirc_trace(Timing* trace) {
    static const bool bits[12] = {
        false, true, false, true, false, true, false,
        true, false, true, false, false,
    };
    size_t count = 0;
    append(trace, &count, false, 10000U);
    append(trace, &count, true, 2400U);
    append(trace, &count, false, 600U);
    for(size_t bit = 0; bit < 12U; ++bit) {
        append(trace, &count, true, bits[bit] ? 1200U : 600U);
        if(bit + 1U < 12U) append(trace, &count, false, 600U);
    }
    return count;
}

static bool drain_and_match(
    InfraredEncoderHandler* encoder,
    const Timing* expected,
    size_t expected_count) {
    size_t count = 0;
    uint32_t duration = 0;
    bool level = false;
    for(;;) {
        const InfraredStatus status = infrared_encode(encoder, &duration, &level);
        if(status != InfraredStatusOk && status != InfraredStatusDone) return false;
        if(count >= expected_count || level != expected[count].level || duration != expected[count].duration) {
            return false;
        }
        ++count;
        if(status == InfraredStatusDone) return count == expected_count;
    }
}

int32_t b037_test_ir_encode_02_app(void* context) {
    (void)context;
    Timing nec[80], sirc[80];
    const size_t nec_count = build_nec_trace(nec, false);
    const size_t sirc_count = build_sirc_trace(sirc);
    if(nec_count != 68U || sirc_count != 26U) return 1;
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    if(!encoder) return 2;
    const InfraredMessage first = {
        .protocol = InfraredProtocolNEC, .address = 0x10U, .command = 0x5AU, .repeat = false,
    };
    infrared_reset_encoder(encoder, &first);
    if(!drain_and_match(encoder, nec, nec_count)) {
        infrared_free_encoder(encoder);
        return 3;
    }
    const InfraredMessage second = {
        .protocol = InfraredProtocolSIRC, .address = 5U, .command = 0x2AU, .repeat = false,
    };
    infrared_reset_encoder(encoder, &second);
    const bool matches = drain_and_match(encoder, sirc, sirc_count);
    infrared_free_encoder(encoder);
    return matches ? 0 : 4;
}

int32_t b037_test_ir_encode_02_app(void*);
int main(void){return b037_test_ir_encode_02_app(0);}
