#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_07_main(void* context) {
    UNUSED(context);
    const uint32_t status = 0xA5U;
    furi_check(bit_lib_bit_is_set(status, 0));
    furi_check(bit_lib_bit_is_set(status, 7));
    furi_check(bit_lib_bit_is_not_set(status, 4));
    furi_check(bit_lib_get_bit_count(status) == 4U);
    return 0;
}
