#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_03_app(void* p) {
    UNUSED(p);
    uint8_t bytes[2] = {0U, 0U};
    furi_check(hex_chars_to_uint8("01aF", bytes));
    furi_check(bytes[0] == 0x01U && bytes[1] == 0xAFU);
    return 0;
}
