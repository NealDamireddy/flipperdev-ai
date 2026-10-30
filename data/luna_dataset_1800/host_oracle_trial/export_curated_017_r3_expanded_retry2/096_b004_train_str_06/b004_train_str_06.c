#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_06_app(void* p) {
    UNUSED(p);
    FuriString* digits = furi_string_alloc_set_str("0123456");
    furi_string_mid(digits, 2U, 3U);
    furi_check(furi_string_equal_str(digits, "234"));
    furi_check(furi_string_size(digits) == 3U);
    furi_string_free(digits);
    return 0;
}
