#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_10_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "First", "retained"));
    FuriString* value = furi_string_alloc(); furi_check(value);
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "First", value));
    furi_check(strcmp(furi_string_get_cstr(value), "retained") == 0);
    furi_check(flipper_format_seek_to_end(ff));
    furi_check(flipper_format_write_string_cstr(ff, "Second", "appended"));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "First", value));
    furi_check(strcmp(furi_string_get_cstr(value), "retained") == 0);
    furi_check(flipper_format_read_string(ff, "Second", value));
    furi_check(strcmp(furi_string_get_cstr(value), "appended") == 0);
    furi_string_free(value); flipper_format_free(ff); return 0;
}
