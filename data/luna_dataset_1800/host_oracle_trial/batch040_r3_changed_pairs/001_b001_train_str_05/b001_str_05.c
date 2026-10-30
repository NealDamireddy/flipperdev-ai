#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_05_app(void* p) {
    UNUSED(p);
    FuriString* s = furi_string_alloc_set_str("red,red,blue");
    furi_string_replace_all_str(s, "red", "x");
    furi_check(furi_string_equal_str(s, "x,x,blue"));
    furi_string_free(s);
    return 0;
}
