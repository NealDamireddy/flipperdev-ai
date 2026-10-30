#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_04_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "FutureCalibration", "rev-c"));
    furi_check(flipper_format_write_string_cstr(ff, "DisplayName", "station-7"));
    FuriString* name = furi_string_alloc(); furi_check(name);
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "DisplayName", name));
    furi_check(strcmp(furi_string_get_cstr(name), "station-7") == 0);
    furi_string_free(name); flipper_format_free(ff); return 0;
}
