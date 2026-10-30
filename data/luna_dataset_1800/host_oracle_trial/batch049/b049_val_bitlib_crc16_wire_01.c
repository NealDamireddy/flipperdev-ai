#include <core/check.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint8_t channel;
    uint8_t flags;
    uint8_t reading;
} SensorRecord;

static bool parse_wire_record(const uint8_t frame[6], SensorRecord* published) {
    const uint16_t computed = bit_lib_crc16(frame, 4U, 0x8005U, 0x0000U, true, true, 0x0000U);
    const uint16_t received = (uint16_t)frame[4] | ((uint16_t)frame[5] << 8U);
    if(computed != received) {
        return false;
    }
    const uint16_t reversed_word = ((uint16_t)frame[2] << 8U) | frame[3];
    const uint16_t logical_word = bit_lib_reverse_16_fast(reversed_word);
    const SensorRecord staged = {
        .channel = (uint8_t)((logical_word >> 12U) & 0x0FU),
        .flags = (uint8_t)((logical_word >> 8U) & 0x0FU),
        .reading = (uint8_t)(logical_word & 0xFFU),
    };
    *published = staged;
    return true;
}

int32_t b049_val_bitlib_crc16_wire_01_app(void* context) {
    (void)context;
    static const uint8_t check_vector[9] = {'1','2','3','4','5','6','7','8','9'};
    furi_check(bit_lib_crc16(check_vector, sizeof(check_vector), 0x8005U, 0x0000U, true, true, 0x0000U) == 0xBB3DU);

    /* Independent CRC-16/ARC fixture: header 6C 21 and bit-reversed word D2 A5. */
    uint8_t frame[6] = {0x6CU,0x21U,0xD2U,0xA5U,0xD1U,0x81U};
    SensorRecord published = {.channel = 1U,.flags = 2U,.reading = 3U};
    furi_check(parse_wire_record(frame, &published));
    furi_check(published.channel == 0x0AU && published.flags == 0x05U && published.reading == 0x4BU);

    const SensorRecord previous = published;
    frame[4] ^= 0x01U;
    furi_check(!parse_wire_record(frame, &published));
    furi_check(published.channel == previous.channel && published.flags == previous.flags && published.reading == previous.reading);
    return 0;
}
