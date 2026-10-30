#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_02_app(void* p) {
    UNUSED(p);
    uint8_t out[5] = {0U};
    furi_check(varint_uint32_length(UINT32_MAX) == 5U);
    furi_check(varint_uint32_pack(UINT32_MAX, out) == 5U);
    uint32_t decoded = 0U;
    furi_check(varint_uint32_unpack(&decoded, out, 5U) == 5U);
    furi_check(decoded == UINT32_MAX);
    return 0;
}
