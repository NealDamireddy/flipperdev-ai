#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b001_var_06_app(void* p) {
    UNUSED(p);
    const uint8_t input[] = {0xACU, 0x02U, 0x7FU};
    uint32_t value = 0U;
    furi_check(varint_uint32_unpack(&value, input, sizeof(input)) == 2U);
    furi_check(value == 300U);
    return 0;
}
