#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_01_app(void* p) {
    UNUSED(p);
    uint8_t value = 0U;
    furi_check(hex_char_to_uint8('a', 'F', &value));
    furi_check(value == 0xAFU);
    return 0;
}
