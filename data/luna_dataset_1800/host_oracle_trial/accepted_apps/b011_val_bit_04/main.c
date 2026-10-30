#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b011_val_bit_04_main(void* context) {
    UNUSED(context);
    uint8_t window[2] = {0xA5U, 0x3CU};
    bit_lib_push_bit(window, 2U, true);
    furi_check(window[0] == 0x4AU && window[1] == 0x79U);
    return 0;
}
