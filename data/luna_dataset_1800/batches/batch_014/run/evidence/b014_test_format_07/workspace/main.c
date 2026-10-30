#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_07_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Tag", "old-primary"));
    furi_check(flipper_format_write_string_cstr(ff, "Tag", "legacy-secondary"));
    furi_check(flipper_format_update_string_cstr(ff, "Tag", "new-primary"));
    FuriString* tag = furi_string_alloc(); furi_check(tag);
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_read_string(ff, "Tag", tag));
    furi_check(strcmp(furi_string_get_cstr(tag), "new-primary") == 0);
    furi_check(flipper_format_read_string(ff, "Tag", tag));
    furi_check(strcmp(furi_string_get_cstr(tag), "legacy-secondary") == 0);
    furi_string_free(tag); flipper_format_free(ff); return 0;
}
