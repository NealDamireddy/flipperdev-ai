#include <furi.h>
#include <furi/core/string.h>

int32_t b004_train_str_03_app(void* p) {
    UNUSED(p);
    FuriString* path = furi_string_alloc_set_str("rack/left/right");
    furi_check(furi_string_search_char(path, '/', 2U) == 4U);
    furi_string_free(path);
    return 0;
}
