#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b001_hex_04_app(void* p) {
    UNUSED(p);
    uint64_t value = 0U;
    furi_check(hex_chars_to_uint64("0123456789aBcDeF", &value));
    furi_check(value == UINT64_C(0x0123456789ABCDEF));
    return 0;
}
