#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b004_train_hex_01_app(void* p) {
    UNUSED(p);
    uint8_t nibble = 0U;
    furi_check(hex_char_to_hex_nibble('9', &nibble));
    furi_check(nibble == 9U);
    furi_check(!hex_char_to_hex_nibble('z', &nibble));
    furi_check(nibble == 9U);
    return 0;
}
