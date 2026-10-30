#include <furi.h>
#include <lib/toolbox/manchester_encoder.h>
#include <lib/toolbox/manchester_decoder.h>


int32_t b007_test_manchester_03_main(void* context) {
    UNUSED(context);
    ManchesterEncoderState state = {0}; ManchesterEncoderResult result;
    manchester_encoder_reset(&state); furi_check(manchester_encoder_advance(&state, false, &result));
    furi_check(manchester_encoder_advance(&state, true, &result)); furi_check(result == ManchesterEncoderResultLongLow);
    ManchesterEncoderResult final = manchester_encoder_finish(&state);
    furi_check(final == ManchesterEncoderResultShortHigh && state.step == 0U);
    return 0;
}
