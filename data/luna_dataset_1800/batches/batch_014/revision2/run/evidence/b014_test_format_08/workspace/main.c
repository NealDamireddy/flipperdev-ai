#include <furi.h>
#include <furi/core/string.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

#include <stdint.h>
int32_t b014_test_format_08_main(void* context) {
    UNUSED(context);
    FlipperFormat* ff = flipper_format_string_alloc(); furi_check(ff);
    const bool written[4] = {true, false, false, true}; bool readback[4] = {false}; uint32_t count = 0U;
    furi_check(flipper_format_write_bool(ff, "Enabled", written, 4U));
    furi_check(flipper_format_rewind(ff));
    furi_check(flipper_format_get_value_count(ff, "Enabled", &count) && count == 4U);
    furi_check(flipper_format_read_bool(ff, "Enabled", readback, 4U));
    for(size_t i = 0; i < 4U; i++) furi_check(readback[i] == written[i]);
    flipper_format_free(ff); return 0;
}
