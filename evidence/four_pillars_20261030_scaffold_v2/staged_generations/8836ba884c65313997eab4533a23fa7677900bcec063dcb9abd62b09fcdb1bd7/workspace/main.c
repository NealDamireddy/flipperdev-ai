#include <furi.h>
#include <toolbox/manchester_encoder.h>

int32_t baseline_app(void* context) {
    (void)context;

    // Zero-initialize an encoder state and reset it
    ManchesterEncoderState state = {0};
    manchester_encoder_reset(&state);

    // Encode a first bit of true and verify ShortLow with advance=true
    ManchesterEncoderResult result;
    bool advanced = manchester_encoder_advance(&state, true, &result);
    furi_check(advanced);
    furi_check(result == ManchesterEncoderResultShortLow);

    // Reset and encode a first bit of false; verify ShortHigh with advance=true
    manchester_encoder_reset(&state);
    advanced = manchester_encoder_advance(&state, false, &result);
    furi_check(advanced);
    furi_check(result == ManchesterEncoderResultShortHigh);

    return 0;
}
