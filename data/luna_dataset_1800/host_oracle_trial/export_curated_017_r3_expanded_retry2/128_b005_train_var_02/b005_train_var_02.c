#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_var_02_app(void* p) {
    UNUSED(p);
    const uint8_t stream[] = {0x2AU, 0xACU, 0x02U, 0x80U, 0x01U};
    const uint32_t expected[] = {42U, 300U, 128U};
    size_t cursor = 0U;
    for(size_t i = 0U; i < 3U; ++i) {
        uint32_t value = 0U;
        size_t used = varint_uint32_unpack(&value, stream + cursor, sizeof(stream) - cursor);
        furi_check(value == expected[i] && used > 0U);
        cursor += used;
    }
    furi_check(cursor == sizeof(stream));
    return 0;
}
