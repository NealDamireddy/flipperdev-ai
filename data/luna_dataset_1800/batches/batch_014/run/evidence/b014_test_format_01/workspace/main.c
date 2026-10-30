#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_01_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_header_cstr(ff, "RouteProfile", 2U));
    furi_check(flipper_format_write_string_cstr(ff, "Label", "west entry"));
    FuriString* type = furi_string_alloc(); furi_check(type);
    uint32_t version = 0U;
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_header(ff, type, &version));
    furi_check(strcmp(furi_string_get_cstr(type), "RouteProfile") == 0 && version == 2U);
    FuriString* label = furi_string_alloc(); furi_check(label);
    furi_check(flipper_format_read_string(ff, "Label", label));
    furi_check(strcmp(furi_string_get_cstr(label), "west entry") == 0);
    furi_string_free(label); furi_string_free(type); flipper_format_free(ff);
    return 0;
}
