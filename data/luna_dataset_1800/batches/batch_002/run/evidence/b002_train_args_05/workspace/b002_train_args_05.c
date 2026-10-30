#include <furi.h>
#include #include <lib/toolbox/args.h>

int32_t b002_train_args_05_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("01aF trailing");
    uint8_t bytes[2] = {0U, 0U};
    furi_check(args_read_hex_bytes(args, bytes, 2U));
    furi_check(bytes[0] == 0x01U && bytes[1] == 0xAFU);
    furi_string_free(args);
    return 0;
}
