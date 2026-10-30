#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b004_train_hex_03_app(void* p) {
    UNUSED(p);
    const uint8_t bytes[2] = {0xABU, 0xC7U};
    uint8_t text[3] = {0U, 0U, 0U};
    uint8_to_hex_chars(bytes, text, 3);
    furi_check(memcmp(text, "ABC", 3U) == 0);
    return 0;
}
