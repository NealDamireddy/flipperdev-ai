#include <furi.h>
#include <lib/bit_lib/bit_lib.h>

int32_t b015_val_bit_04_main(void* context) {
    UNUSED(context);
    const uint8_t payload[2] = {0x56U, 0x00U};
    uint8_t framed[3] = {0};
    size_t written = bit_lib_add_parity(payload, 1U, framed, 2U, 6U, 4U, BitLibParityAlways0);
    furi_check(written == 8U);
    furi_check(bit_lib_test_parity(framed, 2U, 8U, BitLibParityAlways0, 4U));
    bit_lib_set_bit(framed, 3U, true);
    furi_check(!bit_lib_test_parity(framed, 2U, 8U, BitLibParityAlways0, 4U));
    bit_lib_set_bit(framed, 3U, false);
    size_t payload_bits = bit_lib_remove_bit_every_nth(framed, 2U, 8U, 4U);
    furi_check(payload_bits == 6U && bit_lib_get_bits(framed, 2U, 6U) == 0x15U);
    return 0;
}
