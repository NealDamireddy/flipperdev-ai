#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/pretty_format.h>
#include <stdio.h>
int32_t b032_train_pretty_partial_row_padding_app(void* p) {
    UNUSED(p);
    const uint8_t bytes[] = {0x41U, 0x20U, 0x09U};
    FuriString* out = furi_string_alloc();
    pretty_format_bytes_hex_canonical(out, 4U, NULL, bytes, sizeof(bytes));
    printf("[%s]\n", furi_string_get_cstr(out));
    furi_string_free(out);
    return 0;
}
