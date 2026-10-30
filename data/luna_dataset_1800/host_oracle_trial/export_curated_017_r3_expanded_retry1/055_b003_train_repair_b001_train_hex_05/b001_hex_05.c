#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_05_app(void* p) {
    UNUSED(p);
    const uint8_t bytes[2] = {0x03U, 0xE1U};
    uint8_t text[4] = {0U, 0U, 0U, 0U};
    uint8_to_hex_chars(bytes, text, 4);
    furi_check(memcmp(text, "03E1", 4U) == 0);
    return 0;
}
