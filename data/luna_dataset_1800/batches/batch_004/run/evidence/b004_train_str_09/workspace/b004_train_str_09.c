#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_09_app(void* p) {
    UNUSED(p);
    FuriString* value = furi_string_alloc_set_str("busy");
    furi_string_reset(value);
    furi_check(furi_string_empty(value));
    furi_check(furi_string_size(value) == 0U);
    furi_string_push_back(value, 'x');
    furi_check(furi_string_equal_str(value, "x"));
    furi_string_free(value);
    return 0;
}
