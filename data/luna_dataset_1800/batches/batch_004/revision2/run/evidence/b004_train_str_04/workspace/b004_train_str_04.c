#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_04_app(void* p) {
    UNUSED(p);
    FuriString* code = furi_string_alloc_set_str("AB-123-Z");
    furi_string_replace_at(code, 2U, 4U, "Q");
    furi_check(furi_string_equal_str(code, "ABQ-Z"));
    furi_string_free(code);
    return 0;
}
