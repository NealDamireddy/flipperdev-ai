#include <furi.h>
#include <lib/flipper_format/flipper_format.h>

int32_t b011_test_format_03_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Mode", "idle"));
    uint32_t count = 0U;
    furi_check(flipper_format_insert_or_update_string_cstr(ff, "Mode", "active"));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_get_value_count(ff, "Mode", &count) && count == 1U);
    furi_check(flipper_format_insert_or_update_string_cstr(ff, "State", "ready"));
    furi_check(flipper_format_key_exist(ff, "Mode") && flipper_format_key_exist(ff, "State"));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_get_value_count(ff, "State", &count) && count == 1U);
    flipper_format_free(ff); return 0;
}
