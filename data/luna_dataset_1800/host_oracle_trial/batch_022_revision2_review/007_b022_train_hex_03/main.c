#include <furi.h>
#include <lib/toolbox/hex.h>
#include <string.h>

int32_t b022_train_hex_03_app(void* p) {
    UNUSED(p);
    const char* input = "021A2B3C4D5E";
    uint8_t bytes[6] = {0};
    furi_check(strlen(input) == 12U && hex_chars_to_uint8(input, bytes));
    char result[18] = {0};
    for(size_t i = 0; i < 6U; i++) {
        uint8_to_hex_chars(&bytes[i], (uint8_t*)&result[i * 3U], 2);
        if(i < 5U) result[i * 3U + 2U] = ':';
    }
    furi_check(strcmp(result, "02:1A:2B:3C:4D:5E") == 0);
    return 0;
}
