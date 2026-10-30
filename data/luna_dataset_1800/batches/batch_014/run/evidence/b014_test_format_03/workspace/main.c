#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_03_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Extension", "future-v2"));
    furi_check(flipper_format_write_string_cstr(ff, "Known", "base-v1"));
    FuriString* value = furi_string_alloc(); furi_check(value);
    flipper_format_set_strict_mode(ff, true);
    furi_check(flipper_format_rewind(ff));
    furi_check(!flipper_format_read_string(ff, "Known", value));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "Extension", value));
    furi_check(strcmp(furi_string_get_cstr(value), "future-v2") == 0);
    furi_check(flipper_format_read_string(ff, "Known", value));
    furi_check(strcmp(furi_string_get_cstr(value), "base-v1") == 0);
    furi_string_free(value); flipper_format_free(ff); return 0;
}
