#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b004_train_hex_04_app(void* p) {
    UNUSED(p);
    uint8_t bytes[2] = {0U, 0xEEU};
    furi_check(!hex_chars_to_uint8("12G4", bytes));
    furi_check(bytes[0] == 0x12U);
    furi_check(bytes[1] == 0xEEU);
    return 0;
}
