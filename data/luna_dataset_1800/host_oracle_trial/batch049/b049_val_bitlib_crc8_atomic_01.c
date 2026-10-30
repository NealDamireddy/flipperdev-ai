#include <core/check.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

static bool admit_crc8_record(const uint8_t* payload, size_t size, uint8_t checksum, uint8_t* published, bool* valid) {
    const uint8_t computed = (uint8_t)bit_lib_crc8(payload, size, 0x07U, 0x00U, false, false, 0x00U);
    if(computed != checksum) {
        return false;
    }
    memcpy(published, payload, size);
    *valid = true;
    return true;
}

int32_t b049_val_bitlib_crc8_atomic_01_app(void* context) {
    (void)context;
    static const uint8_t known_payload[9] = {'1','2','3','4','5','6','7','8','9'};
    static const uint8_t original_output[9] = {0xE1U,0xE2U,0xE3U,0xE4U,0xE5U,0xE6U,0xE7U,0xE8U,0xE9U};
    uint8_t published[9];
    memcpy(published, original_output, sizeof(published));
    bool valid = false;
    furi_check(admit_crc8_record(known_payload, sizeof(known_payload), 0xF4U, published, &valid));
    furi_check(valid);
    furi_check(memcmp(published, known_payload, sizeof(published)) == 0);

    uint8_t before_bad[9];
    memcpy(before_bad, published, sizeof(before_bad));
    bool remains_valid = true;
    furi_check(!admit_crc8_record(known_payload, sizeof(known_payload), 0xF5U, published, &remains_valid));
    furi_check(remains_valid);
    furi_check(memcmp(published, before_bad, sizeof(published)) == 0);
    return 0;
}
