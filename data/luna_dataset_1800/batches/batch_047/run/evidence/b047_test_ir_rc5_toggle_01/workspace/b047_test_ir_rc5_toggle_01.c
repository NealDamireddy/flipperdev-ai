#include <furi.h>
#include <lib/infrared/encoder_decoder/infrared.h>
#include <stdint.h>

static void check_rc5_trace(InfraredEncoderHandler* encoder, const bool expected_level[29]) {
    for(size_t i = 0U; i < 29U; ++i) {
        uint32_t duration = 0U;
        bool level = false;
        const InfraredStatus status = infrared_encode(encoder, &duration, &level);
        furi_check(status == ((i == 28U) ? InfraredStatusDone : InfraredStatusOk));
        furi_check(level == expected_level[i]);
        furi_check(duration == ((i == 0U) ? 27000U : 888U));
    }
}

int32_t b047_test_ir_rc5_toggle_01_app(void* context) {
    UNUSED(context);
    static const bool toggle_clear[29] = {
        false,true,false,true,false,false,true,false,true,false,true,true,false,false,true,
        true,false,true,false,false,true,true,false,false,true,true,false,false,true
    };
    static const bool toggle_set[29] = {
        false,true,false,true,false,true,false,false,true,false,true,true,false,false,true,
        true,false,true,false,false,true,true,false,false,true,true,false,false,true
    };
    const InfraredMessage message = {InfraredProtocolRC5, 5U, 0x2AU, false};
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    furi_check(encoder);
    infrared_reset_encoder(encoder, &message);
    check_rc5_trace(encoder, toggle_clear);
    infrared_reset_encoder(encoder, &message);
    check_rc5_trace(encoder, toggle_set);
    infrared_free_encoder(encoder);
    return 0;
}
