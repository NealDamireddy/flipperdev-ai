#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_07_app(void* p) {
    UNUSED(p);
    FuriString* original = furi_string_alloc_set_str("draft");
    FuriString* copy = furi_string_alloc_set(original);
    furi_string_set_str(copy, "final");
    furi_check(furi_string_equal_str(original, "draft"));
    furi_check(furi_string_equal_str(copy, "final"));
    furi_string_free(copy);
    furi_string_free(original);
    return 0;
}
