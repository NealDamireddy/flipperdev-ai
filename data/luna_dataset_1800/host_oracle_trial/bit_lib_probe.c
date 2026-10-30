/* Known-value probe of the original pinned bit_lib implementation. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <lib/bit_lib/bit_lib.h>

int main(void) {
    const uint8_t payload[1] = {0x56U};
    uint8_t framed[2] = {0U, 0U};
    size_t written = bit_lib_add_parity(
        payload, 0U, framed, 0U, 6U, 4U, BitLibParityAlways0);
    assert(written == 8U);
    assert(bit_lib_test_parity(framed, 0U, 8U, BitLibParityAlways0, 4U));
    size_t decoded = bit_lib_remove_bit_every_nth(framed, 0U, 8U, 4U);
    assert(decoded == 6U);
    assert(bit_lib_get_bits(framed, 0U, 6U) == 0x15U);
    printf("payload=0x%02X framed=%02X%02X decoded=0x%02X bits=%zu\n",
           payload[0], framed[0], framed[1], bit_lib_get_bits(framed, 0U, 6U), decoded);

    bit_lib_set_bit(framed, 3U, true);
    assert(!bit_lib_test_parity(framed, 0U, 8U, BitLibParityAlways0, 4U));
    puts("PASS: corrupting Always0 marker bit 3 invalidates parity.");
    return 0;
}
