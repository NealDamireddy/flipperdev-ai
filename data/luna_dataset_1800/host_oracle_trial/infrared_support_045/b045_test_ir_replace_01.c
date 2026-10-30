#include <infrared.h>
#include <core/check.h>
#include <stdbool.h>
#include <stdint.h>

int32_t b045_test_ir_replace_01_app(void* context) {
    (void)context;
    InfraredEncoderHandler* encoder = infrared_alloc_encoder();
    furi_check(encoder);
    const InfraredMessage abandoned = {InfraredProtocolNEC, 0x10U, 0x5AU, false};
    infrared_reset_encoder(encoder, &abandoned);
    uint32_t duration = 0U;
    bool level = false;
    for(size_t i = 0U; i < 4U; ++i) {
        const InfraredStatus status = infrared_encode(encoder, &duration, &level);
        furi_check(status == InfraredStatusOk);
    }

    const InfraredMessage replacement = {InfraredProtocolSIRC, 5U, 0x2AU, false};
    infrared_reset_encoder(encoder, &replacement);
    static const bool bits[12] = {false,true,false,true,false,true,false,true,false,true,false,false};
    size_t event = 0U;
    const bool prefix_level[3] = {false,true,false};
    const uint32_t prefix_duration[3] = {10000U,2400U,600U};
    for(size_t i = 0U; i < 3U; ++i, ++event) {
        const InfraredStatus status = infrared_encode(encoder, &duration, &level);
        furi_check(status == InfraredStatusOk && level == prefix_level[i] && duration == prefix_duration[i]);
    }
    for(size_t bit = 0U; bit < 12U; ++bit) {
        const uint32_t expected_mark = bits[bit] ? 1200U : 600U;
        const InfraredStatus mark_status = infrared_encode(encoder, &duration, &level);
        const bool final_bit = bit == 11U;
        furi_check(mark_status == (final_bit ? InfraredStatusDone : InfraredStatusOk));
        furi_check(level && duration == expected_mark);
        ++event;
        if(!final_bit) {
            const InfraredStatus space_status = infrared_encode(encoder, &duration, &level);
            furi_check(space_status == InfraredStatusOk && !level && duration == 600U);
            ++event;
        }
    }
    furi_check(event == 26U);
    infrared_free_encoder(encoder);
    return 0;
}
