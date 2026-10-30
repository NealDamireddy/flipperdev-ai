#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_06_app(void* p) {
    UNUSED(p);
    FuriString* left = furi_string_alloc_set_str("left");
    FuriString* right = furi_string_alloc_set_str("right");
    furi_string_swap(left, right);
    furi_check(furi_string_equal_str(left, "right"));
    furi_check(furi_string_equal_str(right, "left"));
    furi_string_free(left);
    furi_string_free(right);
    return 0;
}
