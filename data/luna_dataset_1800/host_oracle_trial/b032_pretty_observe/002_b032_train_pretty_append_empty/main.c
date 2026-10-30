#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/pretty_format.h>
#include <stdio.h>
int32_t b032_train_pretty_append_empty_app(void* p) {
    UNUSED(p);
    const uint8_t byte = 0x2AU;
    FuriString* out = furi_string_alloc_set_str("log:");
    pretty_format_bytes_hex_canonical(out, 1U, "", &byte, 0U);
    furi_check(furi_string_equal_str(out, "log:"));
    pretty_format_bytes_hex_canonical(out, 1U, NULL, &byte, 1U);
    printf("[%s]\n", furi_string_get_cstr(out));
    furi_string_free(out);
    return 0;
}
