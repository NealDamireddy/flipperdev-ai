#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/pretty_format.h>
#include <string.h>
int32_t b032_train_pretty_truncation_cap_app(void* p) {
    UNUSED(p);
    uint8_t bytes[257] = {0}; bytes[256] = 0xA7U;
    FuriString* out = furi_string_alloc();
    pretty_format_bytes_hex_canonical(out, 16U, NULL, bytes, 256U);
    furi_check(strstr(furi_string_get_cstr(out), "Data is too big") == NULL);
    furi_string_reset(out);
    pretty_format_bytes_hex_canonical(out, 16U, NULL, bytes, sizeof(bytes));
    furi_check(strstr(furi_string_get_cstr(out), "Data is too big. Showing only the first 256 bytes.") != NULL);
    furi_check(strstr(furi_string_get_cstr(out), "A7") == NULL);
    furi_string_free(out);
    return 0;
}
