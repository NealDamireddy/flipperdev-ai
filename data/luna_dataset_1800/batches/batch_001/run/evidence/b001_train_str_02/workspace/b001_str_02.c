#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_02_app(void* p) {
    UNUSED(p);
    const char packet[] = "OK
TAIL";
    FuriString* s = furi_string_alloc();
    furi_string_set_strn(s, packet, 4U);
    furi_check(furi_string_equal_str(s, "OK\r\n"));
    furi_check(furi_string_size(s) == 4U);
    furi_string_free(s);
    return 0;
}
