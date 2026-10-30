#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/pretty_format.h>
#include <string.h>
int32_t b032_train_pretty_hex_layout_app(void* p) {
    UNUSED(p);
    const uint8_t record[] = {0x41U, 0x00U, 0x7EU, 0x7FU};
    FuriString* out = furi_string_alloc_set_str("pre");
    pretty_format_bytes_hex_canonical(out, 2U, "R:", record, sizeof(record));
    furi_check(furi_string_equal_str(out, "preR:41 00 |A .\nR:7E 7F |~ ."));
    furi_string_free(out);
    return 0;
}
