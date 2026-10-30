#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_04_app(void* p) {
    UNUSED(p);
    FuriString* s = furi_string_alloc_set_str("a:b:c");
    furi_check(furi_string_search_str(s, ":", 2U) == 3U);
    furi_check(furi_string_search_str(s, "z", 0U) == FURI_STRING_FAILURE);
    furi_string_free(s);
    return 0;
}
