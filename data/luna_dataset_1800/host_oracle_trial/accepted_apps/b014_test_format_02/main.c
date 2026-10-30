#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_02_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Display", "front desk ready"));
    furi_check(flipper_format_write_string_cstr(ff, "Zone", "north wing"));
    FuriString* value = furi_string_alloc(); furi_check(value);
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "Display", value));
    furi_check(strcmp(furi_string_get_cstr(value), "front desk ready") == 0);
    furi_check(flipper_format_read_string(ff, "Zone", value));
    furi_check(strcmp(furi_string_get_cstr(value), "north wing") == 0);
    furi_string_free(value); flipper_format_free(ff); return 0;
}
