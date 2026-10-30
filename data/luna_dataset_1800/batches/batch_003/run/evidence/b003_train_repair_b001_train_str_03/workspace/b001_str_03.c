#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_03_app(void* p) {
    UNUSED(p);
    FuriString* s = furi_string_alloc_set_str("capture.BIN");
    furi_check(furi_string_end_withi_str(s, ".bin"));
    furi_check(!furi_string_end_with_str(s, ".bin"));
    furi_string_free(s);
    return 0;
}
