#include <core/check.h>
#include <lib/bit_lib/bit_lib.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    uint32_t word;
    bool even_parity_bit;
} ParityWord;

static bool publish_even_snapshot(const ParityWord input[4], uint32_t published[4]) {
    uint32_t staged[4];
    for(size_t i = 0U; i < 4U; ++i) {
        const bool required_even_parity_bit = bit_lib_test_parity_32(input[i].word, BitLibParityEven);
        if(required_even_parity_bit != input[i].even_parity_bit) {
            return false;
        }
        staged[i] = input[i].word;
    }
    memcpy(published, staged, sizeof(staged));
    return true;
}

int32_t b049_val_bitlib_parity32_snapshot_01_app(void* context) {
    (void)context;
    static const ParityWord good[4] = {
        {0xA5A55A5AU,false},
        {0xA5A55A5BU,true},
        {0x13579BDFU,false},
        {0x2468ACE0U,false},
    };
    static const uint32_t expected[4] = {0xA5A55A5AU,0xA5A55A5BU,0x13579BDFU,0x2468ACE0U};
    furi_check(!bit_lib_test_parity_32(good[0].word, BitLibParityEven));
    furi_check(bit_lib_test_parity_32(good[1].word, BitLibParityEven));
    furi_check(bit_lib_test_parity_32(good[0].word, BitLibParityOdd));
    furi_check(!bit_lib_test_parity_32(good[1].word, BitLibParityOdd));

    uint32_t published[4] = {0U,0U,0U,0U};
    furi_check(publish_even_snapshot(good, published));
    furi_check(memcmp(published, expected, sizeof(expected)) == 0);

    ParityWord damaged[4];
    memcpy(damaged, good, sizeof(good));
    damaged[2].even_parity_bit = true;
    const uint32_t previous[4] = {published[0],published[1],published[2],published[3]};
    furi_check(!publish_even_snapshot(damaged, published));
    furi_check(memcmp(published, previous, sizeof(previous)) == 0);
    return 0;
}
