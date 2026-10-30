#include <furi.h>
#include <lib/flipper_format/flipper_format.h>

int32_t b011_test_format_04_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Left", "keep-left"));
    furi_check(flipper_format_write_string_cstr(ff, "Remove", "discard"));
    furi_check(flipper_format_write_string_cstr(ff, "Right", "keep-right"));
    furi_check(flipper_format_delete_key(ff, "Remove"));
    furi_check(flipper_format_key_exist(ff, "Left"));
    furi_check(!flipper_format_key_exist(ff, "Remove"));
    furi_check(flipper_format_key_exist(ff, "Right"));
    flipper_format_free(ff); return 0;
}
