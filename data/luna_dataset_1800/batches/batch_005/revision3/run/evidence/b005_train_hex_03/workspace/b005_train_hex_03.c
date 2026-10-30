#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b005_train_hex_03_app(void* p) {
    UNUSED(p);
    const char input[] = "A10G";
    size_t invalid = sizeof(input) - 1U;
    for(size_t i = 0U; i < sizeof(input) - 1U; ++i) {
        uint8_t nibble = 0U;
        if(!hex_char_to_hex_nibble(input[i], &nibble)) { invalid = i; break; }
    }
    furi_check(invalid == 3U);
    furi_check(invalid / 2U == 1U && (invalid % 2U) == 1U);
    return 0;
}
