#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/hex.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_hex_02_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("FRAME 010203 55BC801D");
    FuriString* word = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, word) && furi_string_equal_str(word, "FRAME"));
    furi_check(args_read_string_and_trim(args, word));
    uint8_t payload[4] = {0U};
    furi_check(hex_chars_to_uint8(furi_string_get_cstr(word), payload));
    furi_check(args_read_string_and_trim(args, word) && furi_string_empty(args));
    uint32_t expected = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(word), &end, &expected, 16U) == StrintParseNoError);
    furi_check(*end == '\0');
    uint32_t actual = crc32_calc_buffer(0U, payload, 3U);
    furi_check(actual == expected);
    furi_string_free(word); furi_string_free(args);
    return 0;
}
