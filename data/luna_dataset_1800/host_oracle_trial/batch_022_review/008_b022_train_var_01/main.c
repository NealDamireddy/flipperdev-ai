#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b022_train_var_01_app(void* p) {
    UNUSED(p);
    const int32_t deltas[] = {1000, 5, -7, 32};
    uint8_t wire[20] = {0};
    size_t written = 0U;
    for(size_t i = 0; i < 4U; i++) written += varint_int32_pack(deltas[i], wire + written);
    const int32_t expected[] = {1000, 1005, 998, 1030};
    int32_t current = 0, minimum = INT32_MAX, maximum = INT32_MIN;
    size_t cursor = 0U;
    for(size_t i = 0; i < 4U; i++) {
        int32_t delta = 0;
        size_t consumed = varint_int32_unpack(&delta, wire + cursor, written - cursor);
        furi_check(consumed > 0U && cursor + consumed <= written);
        cursor += consumed;
        current += delta;
        furi_check(current == expected[i]);
        if(current < minimum) minimum = current;
        if(current > maximum) maximum = current;
    }
    furi_check(cursor == written && minimum == 998 && maximum == 1030);
    return 0;
}
