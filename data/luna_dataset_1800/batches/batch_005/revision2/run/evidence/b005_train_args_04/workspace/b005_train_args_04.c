#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b005_train_args_04_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("A21G");
    FuriString* token = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, token) && furi_string_empty(args));
    size_t invalid_offset = FURI_STRING_FAILURE;
    for(size_t i = 0U; i < furi_string_size(token); ++i) {
        uint8_t nibble = 0U;
        if(!hex_char_to_hex_nibble(furi_string_get_char(token, i), &nibble)) {
            invalid_offset = i;
            break;
        }
    }
    furi_check(invalid_offset == 3U);
    furi_string_free(token); furi_string_free(args);
    return 0;
}
