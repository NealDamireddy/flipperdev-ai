#include <furi.h>
#include <lib/toolbox/hex.h>

int32_t b004_train_hex_05_app(void* p) {
    UNUSED(p);
    uint64_t value = 0U;
    furi_check(!hex_chars_to_uint64("0123456789ABCDEG", &value));
    return 0;
}
