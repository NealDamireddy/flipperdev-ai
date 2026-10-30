#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b004_train_hex_02_app(void* p) {
    UNUSED(p);
    uint8_t byte = 0U;
    furi_check(hex_chars_to_uint8("A5F", &byte));
    furi_check(byte == 0xA5U);
    return 0;
}
