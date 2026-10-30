#include <furi.h>
#include <toolbox/manchester_decoder.h>

int32_t b064_test_manchester_decode_trace_01_app(void* context) {
    (void)context;
    static const ManchesterEvent events[5] = {
        ManchesterEventShortHigh,
        ManchesterEventShortLow,
        ManchesterEventLongHigh,
        ManchesterEventLongLow,
        ManchesterEventLongHigh,
    };
    static const bool expected_bits[4] = {true, false, true, false};
    ManchesterState state = ManchesterStateMid1;
    bool decoded[4] = {false, false, false, false};
    size_t decoded_count = 0U;
    for(size_t i = 0U; i < sizeof(events) / sizeof(events[0]); i++) {
        ManchesterState next_state = state;
        bool bit = false;
        bool emitted = manchester_advance(state, events[i], &next_state, &bit);
        state = next_state;
        if(emitted) {
            furi_check(decoded_count < sizeof(decoded) / sizeof(decoded[0]));
            decoded[decoded_count] = bit;
            decoded_count++;
        }
    }
    furi_check(decoded_count == sizeof(expected_bits) / sizeof(expected_bits[0]));
    for(size_t i = 0U; i < sizeof(expected_bits) / sizeof(expected_bits[0]); i++) {
        furi_check(decoded[i] == expected_bits[i]);
    }
    furi_check(state == ManchesterStateMid0);
    return 0;
}
