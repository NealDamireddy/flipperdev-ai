#include <furi.h>
#include <lib/flipper_format/flipper_format.h>

int32_t b011_test_format_01_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    furi_check(flipper_format_write_string_cstr(ff, "Device", "SensorCache"));
    furi_check(flipper_format_write_string_cstr(ff, "Unit", "celsius"));
    uint32_t count = 0U;
    furi_check(flipper_format_key_exist(ff, "Device") && flipper_format_key_exist(ff, "Unit"));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_get_value_count(ff, "Device", &count) && count == 1U);
    flipper_format_free(ff); return 0;
}
