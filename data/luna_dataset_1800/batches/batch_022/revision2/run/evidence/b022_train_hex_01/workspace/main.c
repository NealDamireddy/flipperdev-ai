#include <furi.h>
#include <lib/toolbox/hex.h>
#include <string.h>

int32_t b022_train_hex_01_app(void* p) {
    UNUSED(p);
    const char* text = "3A7FC2";
    uint8_t rgb[3] = {0};
    furi_check(strlen(text) == 6U);
    furi_check(hex_chars_to_uint8(text, rgb));
    uint8_t min = rgb[0], max = rgb[0];
    for(size_t i = 1; i < 3U; i++) { if(rgb[i] < min) min = rgb[i]; if(rgb[i] > max) max = rgb[i]; }
    furi_check(rgb[0] == 58U && rgb[1] == 127U && rgb[2] == 194U);
    furi_check((uint8_t)(max - min) == 136U);
    char canonical[7] = {0};
    uint8_to_hex_chars(rgb, (uint8_t*)canonical, 6);
    furi_check(strcmp(canonical, "3A7FC2") == 0);
    return 0;
}
