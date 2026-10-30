#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_04_app(void* p) {
    UNUSED(p);
    uint8_t out[5] = {0xFFU};
    furi_check(varint_uint32_pack(0U, out) == 1U);
    furi_check(out[0] == 0U);
    uint32_t value = 99U;
    furi_check(varint_uint32_unpack(&value, out, 1U) == 1U);
    furi_check(value == 0U);
    return 0;
}
