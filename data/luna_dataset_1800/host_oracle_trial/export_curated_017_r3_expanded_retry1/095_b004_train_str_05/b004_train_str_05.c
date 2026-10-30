#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_05_app(void* p) {
    UNUSED(p);
    FuriString* value = furi_string_alloc_set_str("___user_name__");
    furi_string_trim(value, "_");
    furi_check(furi_string_equal_str(value, "user_name"));
    furi_string_free(value);
    return 0;
}
