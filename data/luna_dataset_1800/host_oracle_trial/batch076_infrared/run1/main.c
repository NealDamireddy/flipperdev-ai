#include <infrared.h>
#include <furi.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    bool level;
    uint32_t duration;
} Timing;

static size_t build_sirc20_record(Timing* trace, size_t capacity, const bool bits[20], bool include_initial_idle) {
    size_t count = 0U;
    if(include_initial_idle) {
        furi_check(count < capacity);
        trace[count++] = (Timing){.level = false, .duration = 10000U};
    }
    furi_check(count + 2U < capacity);
    trace[count++] = (Timing){.level = true, .duration = 2400U};
    trace[count++] = (Timing){.level = false, .duration = 600U};
    for(size_t index = 0U; index < 20U; index++) {
        furi_check(count < capacity);
        trace[count++] = (Timing){.level = true, .duration = bits[index] ? 1200U : 600U};
        if(index + 1U < 20U) {
            furi_check(count < capacity);
            trace[count++] = (Timing){.level = false, .duration = 600U};
        }
    }
    furi_check(count < capacity);
    trace[count++] = (Timing){.level = false, .duration = 10000U};
    return count;
}

static InfraredMessage decode_record(
    InfraredDecoderHandler* decoder,
    const bool bits[20],
    bool include_initial_idle) {
    Timing trace[48];
    const size_t count = build_sirc20_record(trace, sizeof(trace) / sizeof(trace[0]), bits, include_initial_idle);
    const InfraredMessage* borrowed = NULL;
    for(size_t index = 0U; index < count; index++) {
        const InfraredMessage* current = infrared_decode(decoder, trace[index].level, trace[index].duration);
        if(index + 1U == count) {
            borrowed = current;
        } else {
            furi_check(current == NULL);
        }
    }
    furi_check(borrowed);
    return *borrowed;
}

int32_t b076_test_ir_sirc20_extended_address_catalog_01_app(void* context) {
    (void)context;
    static const bool address_0234_bits[20] = {
        false, true, false, true, false, true, false,
        false, false, true, false, true, true, false,
        false, false, true, false, false, false,
    };
    static const bool address_1234_bits[20] = {
        false, true, false, true, false, true, false,
        false, false, true, false, true, true, false,
        false, false, true, false, false, true,
    };
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    furi_check(decoder);
    const InfraredMessage first = decode_record(decoder, address_0234_bits, true);
    const InfraredMessage second = decode_record(decoder, address_1234_bits, false);
    infrared_free_decoder(decoder);
    furi_check(first.protocol == InfraredProtocolSIRC20 && first.command == 0x2AU);
    furi_check(first.address == 0x0234U && !first.repeat);
    furi_check(second.protocol == InfraredProtocolSIRC20 && second.command == 0x2AU);
    furi_check(second.address == 0x1234U && !second.repeat);
    furi_check(first.address != second.address);
    return 0;
}
