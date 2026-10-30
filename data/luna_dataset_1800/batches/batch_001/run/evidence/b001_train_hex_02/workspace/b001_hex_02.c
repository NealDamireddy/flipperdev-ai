#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_02_app(void* p) {
    UNUSED(p);
    uint8_t value = 0x5AU;
    furi_check(!hex_char_to_uint8('G', '1', &value));
    furi_check(value == 0x5AU);
    return 0;
}
