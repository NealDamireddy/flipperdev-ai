#include <furi.h>
#include <core/string.h>
#include <inttypes.h>
#include <lib/toolbox/pretty_format.h>
#include <stdint.h>
#include <string.h>

static bool append_indexed_dump(
    FuriString* output,
    const uint8_t* data,
    size_t data_size,
    size_t bytes_per_line) {
    if(output == NULL || bytes_per_line == 0U || bytes_per_line > 16U ||
       (data == NULL && data_size != 0U)) {
        return false;
    }
    FuriString* staged = furi_string_alloc();
    size_t offset = 0U;
    while(offset < data_size) {
        size_t row_size = bytes_per_line;
        if(row_size > data_size - offset) {
            row_size = data_size - offset;
        }
        furi_string_cat_printf(staged, "%04" PRIXPTR ": ", (uintptr_t)offset);
        pretty_format_bytes_hex_canonical(staged, bytes_per_line, NULL, data + offset, row_size);
        furi_string_push_back(staged, '\n');
        offset += row_size;
    }
    furi_string_cat(output, staged);
    furi_string_free(staged);
    return true;
}

static size_t count_ascii_char(const char* text, char target) {
    size_t count = 0U;
    const char* cursor = text;
    while((cursor = strchr(cursor, target)) != NULL) {
        count++;
        cursor++;
    }
    return count;
}

int32_t b032_train_pretty_hex_layout_app(void* p) {
    UNUSED(p);
    const uint8_t record[] = {0x41U, 0x00U, 0x7EU, 0x7FU};
    FuriString* out = furi_string_alloc_set_str("pre");
    pretty_format_bytes_hex_canonical(out, 2U, "R:", record, sizeof(record));
    furi_check(furi_string_equal_str(out, "preR:41 00 |A .\nR:7E 7F |~ ."));

    uint8_t data[300];
    for(size_t i = 0U; i < sizeof(data); i++) {
        data[i] = (uint8_t)i;
    }
    FuriString* dump = furi_string_alloc_set_str("capture\n");
    furi_check(append_indexed_dump(dump, data, sizeof(data), 16U));
    const char* rendered = furi_string_get_cstr(dump);
    furi_check(strncmp(rendered, "capture\n0000: 00 01 02 03", 25U) == 0);
    furi_check(strstr(rendered, "0010: 10 11 12 13 14 15") != NULL);
    furi_check(strstr(rendered, "0120: 20 21 22 23 24 25 26 27 28 29 2A 2B") != NULL);
    furi_check(strstr(rendered, "|  !") != NULL);
    furi_check(count_ascii_char(rendered, '\n') == 20U);
    furi_check(strstr(rendered, "Data is too big") == NULL);

    FuriString* prior = furi_string_alloc_set_str(rendered);
    furi_check(append_indexed_dump(dump, NULL, 0U, 16U));
    furi_check(furi_string_equal(dump, prior));
    furi_check(!append_indexed_dump(dump, data, sizeof(data), 0U));
    furi_check(furi_string_equal(dump, prior));
    furi_check(!append_indexed_dump(dump, data, sizeof(data), 17U));
    furi_check(furi_string_equal(dump, prior));
    furi_string_free(prior);
    furi_string_free(dump);
    furi_string_free(out);
    return 0;
}
