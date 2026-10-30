#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_06_app(void* p) {
    UNUSED(p);
    const uint8_t byte = 0xABU;
    uint8_t output = 0x7CU;
    uint8_to_hex_chars(&byte, &output, 0);
    furi_check(output == 0x7CU);
    return 0;
}
