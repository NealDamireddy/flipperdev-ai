#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/strint.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_args_05_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("--max-payload 128");
    FuriString* option = furi_string_alloc();
    furi_check(args_read_string_and_trim(args, option));
    furi_check(furi_string_equal_str(option, "--max-payload"));
    furi_string_free(option);
    uint32_t limit = 0U; char* end = NULL;
    furi_check(strint_to_uint32(furi_string_get_cstr(args), &end, &limit, 10U) == StrintParseNoError);
    furi_check(*end == '\0' && limit > 0U && limit <= 256U);
    uint8_t encoded[5] = {0U};
    furi_check(varint_uint32_pack(limit, encoded) == 2U);
    furi_check(encoded[0] == 0x80U && encoded[1] == 0x01U);
    furi_string_free(args);
    return 0;
}
