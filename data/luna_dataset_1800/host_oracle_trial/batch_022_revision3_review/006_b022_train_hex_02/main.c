#include <furi.h>
#include <lib/toolbox/hex.h>
#include <string.h>

static bool decode_sample(const char* text, int32_t* out) {
    uint8_t b[3] = {0};
    if(strlen(text) != 6U || !hex_chars_to_uint8(text, b)) return false;
    uint32_t raw = ((uint32_t)b[0] << 16) | ((uint32_t)b[1] << 8) | b[2];
    int32_t value = (raw & 0x800000U) ? ((int32_t)raw - 0x1000000) : (int32_t)raw;
    *out = value;
    return true;
}

int32_t b022_train_hex_02_app(void* p) {
    UNUSED(p);
    int32_t sample = 1234;
    furi_check(decode_sample("FFFC18", &sample));
    furi_check(sample == -1000);
    furi_check(!decode_sample("FFG018", &sample));
    furi_check(sample == -1000);
    return 0;
}
