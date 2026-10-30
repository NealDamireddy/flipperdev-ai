#include <furi.h>
#include <lib/toolbox/manchester_encoder.h>

int32_t b013_test_manchester_02_main(void* context) {
    UNUSED(context);
    const bool input[] = {true, true, false};
    ManchesterEncoderState state = {0};
    ManchesterEncoderResult emitted[4];
    size_t input_pos = 0U, emitted_count = 0U;
    manchester_encoder_reset(&state);
    while(input_pos < 3U) {
        bool consume = manchester_encoder_advance(&state, input[input_pos], &emitted[emitted_count]);
        emitted_count++;
        if(consume) input_pos++;
        furi_check(emitted_count <= 4U);
    }
    furi_check(emitted_count == 4U);
    furi_check(emitted[0] == ManchesterEncoderResultShortLow);
    furi_check(emitted[1] == ManchesterEncoderResultShortHigh);
    furi_check(emitted[2] == ManchesterEncoderResultShortLow);
    furi_check(emitted[3] == ManchesterEncoderResultLongHigh);
    furi_check(manchester_encoder_finish(&state) == ManchesterEncoderResultShortLow);
    furi_check(state.step == 0U);
    return 0;
}
