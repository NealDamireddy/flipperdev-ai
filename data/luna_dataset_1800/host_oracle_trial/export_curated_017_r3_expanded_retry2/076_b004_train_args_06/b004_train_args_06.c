#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_06_app(void* p) {
    UNUSED(p);
    uint8_t value = 0x44U;
    furi_check(args_char_to_hex('B', '2', &value));
    furi_check(value == 0xB2U);
    furi_check(!args_char_to_hex('G', '2', &value));
    furi_check(value == 0xB2U);
    return 0;
}
