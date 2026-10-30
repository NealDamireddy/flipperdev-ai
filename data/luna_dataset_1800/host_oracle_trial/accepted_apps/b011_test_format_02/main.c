#include <furi.h>
#include <lib/flipper_format/flipper_format.h>

int32_t b011_test_format_02_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "First", "one"));
    furi_check(flipper_format_write_string_cstr(ff, "Second", "two"));
    furi_check(flipper_format_write_string_cstr(ff, "Later", "three"));
    furi_check(flipper_format_rewind(ff));
    size_t before = flipper_format_tell(ff);
    furi_check(flipper_format_key_exist(ff, "Later"));
    furi_check(flipper_format_tell(ff) == before);
    furi_check(!flipper_format_key_exist(ff, "Absent"));
    furi_check(flipper_format_tell(ff) == before);
    flipper_format_free(ff); return 0;
}
