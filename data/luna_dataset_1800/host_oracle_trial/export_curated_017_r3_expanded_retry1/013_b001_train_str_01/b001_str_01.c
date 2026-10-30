#include <furi.h>
#include <furi/core/string.h>

int32_t b001_str_01_app(void* p) {
    UNUSED(p);
    FuriString* s = furi_string_alloc_printf("T=%+d;N=%u", -7, 12U);
    furi_check(furi_string_cmp_str(s, "T=-7;N=12") == 0);
    furi_check(furi_string_size(s) == 9U);
    furi_string_free(s);
    return 0;
}
