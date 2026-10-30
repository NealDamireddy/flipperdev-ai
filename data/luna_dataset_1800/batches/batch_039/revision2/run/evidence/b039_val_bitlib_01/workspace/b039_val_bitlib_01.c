#include <furi.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdint.h>

typedef struct { uint64_t serial; uint16_t sample; uint8_t flags; } Telemetry;
static bool parse_frame(const uint8_t* frame, Telemetry* output) {
    if(bit_lib_get_bits(frame, 0U, 3U) != 5U) return false;
    const uint64_t serial = bit_lib_get_bits_64(frame, 3U, 40U);
    const uint16_t sample = bit_lib_get_bits_16(frame, 43U, 12U);
    const uint8_t flags = bit_lib_get_bits(frame, 55U, 4U);
    if(bit_lib_get_bits(frame, 59U, 5U) != 0U) return false;
    output->serial = serial;
    output->sample = sample;
    output->flags = flags;
    return true;
}
int32_t b039_val_bitlib_01_app(void* context) {
    UNUSED(context);
    static const uint8_t fixture[9] = {0xA0U,0x24U,0x68U,0xACU,0xF1U,0x34U,0xA7U,0x20U,0x00U};
    Telemetry parsed = {0U,0U,0U};
    furi_check(parse_frame(fixture, &parsed));
    furi_check(parsed.serial == 0x0123456789ULL && parsed.sample == 0xA53U && parsed.flags == 9U);
    uint8_t malformed[9];
    for(size_t i = 0; i < sizeof(fixture); ++i) malformed[i] = fixture[i];
    malformed[7] |= 0x01U;
    Telemetry sentinel = {0xAABBCCDDEEFFULL, 0x1234U, 0x5AU};
    furi_check(!parse_frame(malformed, &sentinel));
    furi_check(sentinel.serial == 0xAABBCCDDEEFFULL && sentinel.sample == 0x1234U && sentinel.flags == 0x5AU);
    return 0;
}