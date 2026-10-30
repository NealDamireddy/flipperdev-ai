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
static size_t build_nec_trace(Timing* trace, bool include_gap) {
    static const uint8_t bytes[4] = {0x10U, 0xEFU, 0x5AU, 0xA5U};
    size_t count = 0;
    append(trace, &count, false, 110000U);
    append(trace, &count, true, 9000U);
    append(trace, &count, false, 4500U);
    for(size_t byte = 0; byte < 4U; ++byte) {
        for(size_t bit = 0; bit < 8U; ++bit) {
            const bool value = ((bytes[byte] >> bit) & 1U) != 0U;
            append(trace, &count, true, 560U);
            append(trace, &count, false, value ? 1690U : 560U);
        }
    }
    append(trace, &count, true, 560U);
    if(include_gap) append(trace, &count, false, 110000U);
    return count;
}

int32_t b037_test_ir_reset_01_app(void* context) {
    (void)context;
    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 1;
    static const Timing partial[] = {{false, 110000U}, {true, 9000U}, {false, 1800U}};
    for(size_t i = 0; i < sizeof(partial) / sizeof(partial[0]); ++i) {
        if(infrared_decode(decoder, partial[i].level, partial[i].duration)) {
            infrared_free_decoder(decoder);
            return 2;
        }
    }
    infrared_reset_decoder(decoder);
    Timing fixture[80];
    const size_t count = build_nec_trace(fixture, true);
    InfraredMessage copied = {.protocol = InfraredProtocolUnknown};
    bool found = false;
    for(size_t i = 0; i < count; ++i) {
        const InfraredMessage* message = infrared_decode(decoder, fixture[i].level, fixture[i].duration);
        if(message) { copied = *message; found = true; break; }
    }
    infrared_free_decoder(decoder);
    if(!found) return 3;
    return (copied.protocol == InfraredProtocolNEC && copied.address == 0x10U &&
            copied.command == 0x5AU && !copied.repeat) ? 0 : 4;
}

int32_t b037_test_ir_reset_01_app(void*);
int main(void){return b037_test_ir_reset_01_app(0);}
