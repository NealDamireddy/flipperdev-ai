#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_05_app(void* p) {
    UNUSED(p);
    const int32_t low = (INT32_MIN / 2) + 1;
    uint8_t out[5] = {0U};
    size_t n = varint_int32_pack(low, out);
    furi_check(n == varint_int32_length(low));
    int32_t decoded = 0;
    furi_check(varint_int32_unpack(&decoded, out, n) == n);
    furi_check(decoded == low);
    return 0;
}
