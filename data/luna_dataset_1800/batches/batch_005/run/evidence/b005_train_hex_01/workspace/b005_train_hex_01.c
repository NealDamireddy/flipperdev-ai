#include <furi.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/hex.h>

int32_t b005_train_hex_01_app(void* p) {
    UNUSED(p);
    FuriString* args = furi_string_alloc_set_str("a10f");
    uint8_t payload[2] = {0U, 0U}; uint8_t canonical[4] = {0U};
    furi_check(args_read_hex_bytes(args, payload, 2U));
    furi_check(payload[0] == 0xA1U && payload[1] == 0x0FU);
    uint8_to_hex_chars(payload, canonical, 4);
    furi_check(memcmp(canonical, "A10F", 4U) == 0);
    furi_string_free(args);
    return 0;
}
