#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_08_app(void* p) {
    UNUSED(p);
    FuriString* destination = furi_string_alloc_set_str("old");
    FuriString* source = furi_string_alloc_set_str("transferred");
    furi_string_move(destination, source);
    furi_check(furi_string_equal_str(destination, "transferred"));
    furi_string_free(destination);
    return 0;
}
