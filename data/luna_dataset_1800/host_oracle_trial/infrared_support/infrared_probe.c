#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <infrared.h>

typedef struct {
    bool level;
    uint32_t duration;
} Timing;

static void append(Timing* output, size_t* count, bool level, uint32_t duration) {
    assert(*count < 80U);
    output[*count].level = level;
    output[*count].duration = duration;
    ++*count;
}

/* Fixed standard-format fixtures; these expected vectors are independent of the codec output. */
static size_t make_nec_fixture(Timing* output, bool include_gap) {
    static const uint8_t bytes_lsb_first[4] = {0x10U, 0xEFU, 0x5AU, 0xA5U};
    size_t count = 0;
    append(output, &count, false, 110000U);
    append(output, &count, true, 9000U);
    append(output, &count, false, 4500U);
    for(size_t byte = 0; byte < 4U; ++byte) {
        for(size_t bit = 0; bit < 8U; ++bit) {
            bool value = ((bytes_lsb_first[byte] >> bit) & 1U) != 0U;
            append(output, &count, true, 560U);
            append(output, &count, false, value ? 1690U : 560U);
        }
    }
    append(output, &count, true, 560U);
    if(include_gap) append(output, &count, false, 110000U);
    return count;
}

static size_t make_sirc_fixture(Timing* output) {
    /* SIRC sends command LSB-first, then address LSB-first. */
    static const bool data_bits[12] = {
        false, true, false, true, false, true, false,
        true, false, true, false, false,
    };
    size_t count = 0;
    append(output, &count, false, 10000U);
    append(output, &count, true, 2400U);
    append(output, &count, false, 600U);
    for(size_t bit = 0; bit < COUNT_OF(data_bits); ++bit) {
        append(output, &count, true, data_bits[bit] ? 1200U : 600U);
        if(bit + 1U < COUNT_OF(data_bits)) append(output, &count, false, 600U);
    }
    return count;
}

static void check_encoder(InfraredEncoderHandler* encoder, const Timing* expected, size_t count) {
    uint32_t duration = 0;
    bool level = false;
    size_t index = 0;
    while(index < count) {
        InfraredStatus status = infrared_encode(encoder, &duration, &level);
        assert(status == InfraredStatusOk || status == InfraredStatusDone);
        assert(level == expected[index].level);
        assert(duration == expected[index].duration);
        ++index;
        if(status == InfraredStatusDone) break;
    }
    assert(index == count);
}

static InfraredMessage decode_fixture(const Timing* fixture, size_t count) {
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    InfraredMessage copied = {.protocol = InfraredProtocolUnknown, .address = 0, .command = 0, .repeat = false};
    bool found = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* result = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(result) {
            /* Handler owns the result; make the copy before its next operation. */
            copied = *result;
            found = true;
            fprintf(stderr, "decode event %zu: protocol=%d address=%lu command=%lu repeat=%u\n", i,
                    (int)copied.protocol, (unsigned long)copied.address,
                    (unsigned long)copied.command, copied.repeat ? 1U : 0U);
        }
    }
    if(!found) {
        const InfraredMessage* ready = infrared_check_decoder_ready(decoder);
        if(ready) {
            copied = *ready;
            found = true;
            fprintf(stderr, "check-ready: protocol=%d address=%lu command=%lu repeat=%u\n",
                    (int)copied.protocol, (unsigned long)copied.address,
                    (unsigned long)copied.command, copied.repeat ? 1U : 0U);
        }
    }
    infrared_free_decoder(decoder);
    if(!found) fprintf(stderr, "no message from fixture with %zu timings; last=%u/%lu\n", count,
                       fixture[count - 1U].level ? 1U : 0U,
                       (unsigned long)fixture[count - 1U].duration);
    assert(found);
    return copied;
}

static void check_nec_repeat(void) {
    Timing fixture[80];
    size_t count = make_nec_fixture(fixture, true);
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    InfraredMessage first = {.protocol = InfraredProtocolUnknown};
    bool have_first = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* result = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(result) {
            first = *result;
            have_first = true;
        }
    }
    assert(have_first);
    assert(first.protocol == InfraredProtocolNEC && first.address == 0x10U && first.command == 0x5AU && !first.repeat);

    static const Timing repeat_frame[] = {
        {true, 9000U}, {false, 2250U}, {true, 560U},
    };
    bool have_repeat = false;
    InfraredMessage repeated = {.protocol = InfraredProtocolUnknown};
    for(size_t i = 0; i < COUNT_OF(repeat_frame); ++i) {
        const InfraredMessage* result = infrared_decode(decoder, repeat_frame[i].level, repeat_frame[i].duration);
        if(result) {
            repeated = *result;
            have_repeat = true;
        }
    }
    assert(have_repeat);
    assert(repeated.protocol == InfraredProtocolNEC && repeated.address == 0x10U && repeated.command == 0x5AU && repeated.repeat);
    infrared_free_decoder(decoder);
}

int main(void) {
    assert(infrared_get_protocol_by_name("NEC") == InfraredProtocolNEC);
    assert(infrared_get_protocol_by_name("not-a-protocol") == InfraredProtocolUnknown);
    assert(!infrared_is_protocol_valid(InfraredProtocolUnknown));
    assert(infrared_is_protocol_valid(InfraredProtocolNEC));
    assert(infrared_get_protocol_address_length(InfraredProtocolNEC) == 8U);
    assert(infrared_get_protocol_command_length(InfraredProtocolNEC) == 8U);

    Timing nec[80];
    size_t nec_count = make_nec_fixture(nec, false);
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    InfraredMessage nec_message = {
        .protocol = InfraredProtocolNEC,
        .address = 0x10U,
        .command = 0x5AU,
        .repeat = false,
    };
    infrared_reset_encoder(encoder, &nec_message);
    check_encoder(encoder, nec, nec_count);

    Timing nec_with_gap[80];
    size_t nec_decode_count = make_nec_fixture(nec_with_gap, true);
    InfraredMessage decoded = decode_fixture(nec_with_gap, nec_decode_count);
    assert(decoded.protocol == InfraredProtocolNEC);
    assert(decoded.address == 0x10U && decoded.command == 0x5AU && !decoded.repeat);

    Timing sirc[80];
    size_t sirc_count = make_sirc_fixture(sirc);
    InfraredMessage sirc_message = {
        .protocol = InfraredProtocolSIRC,
        .address = 5U,
        .command = 0x2AU,
        .repeat = false,
    };
    /* Switching protocol on the same handler exercises the public reconfiguration lifecycle. */
    infrared_reset_encoder(encoder, &sirc_message);
    check_encoder(encoder, sirc, sirc_count);
    infrared_free_encoder(encoder);

    InfraredMessage sirc_decoded = decode_fixture(sirc, sirc_count);
    assert(sirc_decoded.protocol == InfraredProtocolSIRC);
    assert(sirc_decoded.address == 5U && sirc_decoded.command == 0x2AU && !sirc_decoded.repeat);

    check_nec_repeat();
    puts("infrared source probe passed: metadata, NEC trace/decode/repeat, SIRC trace/decode, encoder protocol switch");
    return 0;
}
