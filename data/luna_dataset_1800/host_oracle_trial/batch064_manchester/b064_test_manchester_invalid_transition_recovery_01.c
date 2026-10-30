#include <furi.h>
#include <toolbox/manchester_decoder.h>

int32_t b064_test_manchester_invalid_transition_recovery_01_app(void* context) {
    (void)context;
    ManchesterState state = ManchesterStateMid1;
    ManchesterState next_state = state;
    bool bit = true;
    furi_check(manchester_advance(state, ManchesterEventLongHigh, &next_state, &bit));
    furi_check(next_state == ManchesterStateMid0 && !bit);
    state = next_state;
    bit = true;
    furi_check(!manchester_advance(state, ManchesterEventLongHigh, &next_state, &bit));
    furi_check(next_state == ManchesterStateMid1);
    furi_check(bit);
    state = next_state;
    furi_check(manchester_advance(state, ManchesterEventLongHigh, &next_state, &bit));
    furi_check(next_state == ManchesterStateMid0 && !bit);
    return 0;
}
