#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_06_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Mode", "quiet"));
    furi_check(flipper_format_write_string_cstr(ff, "Mode", "active"));
    FuriString* mode = furi_string_alloc(); furi_check(mode);
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "Mode", mode));
    furi_check(strcmp(furi_string_get_cstr(mode), "quiet") == 0);
    furi_check(flipper_format_read_string(ff, "Mode", mode));
    furi_check(strcmp(furi_string_get_cstr(mode), "active") == 0);
    furi_string_free(mode); flipper_format_free(ff); return 0;
}
