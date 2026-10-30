#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_03_app(void* p) {
    UNUSED(p);
    uint8_t out[5] = {0U};
    int32_t values[] = {-64, 64};
    for(size_t i = 0U; i < 2U; ++i) {
        size_t n = varint_int32_pack(values[i], out);
        furi_check(n == varint_int32_length(values[i]));
        int32_t decoded = 0;
        furi_check(varint_int32_unpack(&decoded, out, n) == n);
        furi_check(decoded == values[i]);
    }
    return 0;
}
