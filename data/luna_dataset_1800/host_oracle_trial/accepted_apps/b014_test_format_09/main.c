#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_09_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    const float written[3] = {0.5f, -1.25f, 3.75f}; float readback[3] = {0.0f}; uint32_t count = 0U;
    furi_check(flipper_format_write_float(ff, "Scale", written, 3U));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_get_value_count(ff, "Scale", &count) && count == 3U);
    furi_check(flipper_format_read_float(ff, "Scale", readback, 3U));
    for(size_t i = 0; i < 3U; i++) furi_check(readback[i] == written[i]);
    flipper_format_free(ff); return 0;
}
