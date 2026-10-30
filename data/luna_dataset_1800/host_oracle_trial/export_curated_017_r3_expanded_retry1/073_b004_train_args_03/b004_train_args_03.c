#include <furi.h>
#include <lib/toolbox/args.h>

int32_t b004_train_args_03_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("12G4");
    uint8_t bytes[2] = {0xAAU, 0xBBU};
    furi_check(!args_read_hex_bytes(args, bytes, 2U));
    furi_check(bytes[0] == 0x12U);
    furi_check(bytes[1] == 0xBBU);
    furi_string_free(args);
    return 0;
}
