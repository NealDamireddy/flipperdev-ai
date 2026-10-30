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

int32_t b037_test_ir_sirc_01_app(void* context) {
    (void)context;
    Timing fixture[80];
    const size_t count = build_sirc_trace(fixture);
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    bool premature = false;
    for(size_t i = 0; i < count; ++i) {
        if(infrared_decode(decoder, fixture[i].level, fixture[i].duration)) premature = true;
    }
    const InfraredMessage* borrowed = infrared_check_decoder_ready(decoder);
    if(!borrowed) {
        infrared_free_decoder(decoder);
        return 2;
    }
    const InfraredMessage copied = *borrowed;
    infrared_free_decoder(decoder);
    if(premature) return 3;
    if(copied.protocol != InfraredProtocolSIRC || copied.address != 5U ||
       copied.command != 0x2AU || copied.repeat) return 4;
    return 0;
}

int32_t b037_test_ir_sirc_01_app(void*);
int main(void){return b037_test_ir_sirc_01_app(0);}
