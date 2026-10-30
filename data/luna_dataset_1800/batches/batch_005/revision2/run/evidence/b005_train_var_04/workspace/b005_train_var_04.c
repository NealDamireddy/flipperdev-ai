#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_var_04_app(void* p) {
    UNUSED(p);
    const uint8_t available[] = {0x80U};
    size_t cursor = 0U;
    bool complete = (available[cursor] & 0x80U) == 0U;
    if(complete) {
        uint32_t value = 0U;
        cursor += varint_uint32_unpack(&value, available + cursor, sizeof(available) - cursor);
    }
    furi_check(!complete && cursor == 0U);
    return 0;
}
