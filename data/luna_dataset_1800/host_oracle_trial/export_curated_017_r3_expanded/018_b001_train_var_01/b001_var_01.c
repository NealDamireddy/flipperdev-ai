#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_01_app(void* p) {
    UNUSED(p);
    uint8_t out[5] = {0U};
    furi_check(varint_uint32_length(127U) == 1U);
    furi_check(varint_uint32_pack(127U, out) == 1U && out[0] == 0x7FU);
    furi_check(varint_uint32_pack(128U, out) == 2U);
    furi_check(out[0] == 0x80U && out[1] == 0x01U);
    uint32_t value = 0U;
    furi_check(varint_uint32_unpack(&value, out, 2U) == 2U && value == 128U);
    return 0;
}
