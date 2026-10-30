#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_01_app(void* p) {
    UNUSED(p);
    const char payload[] = "123456789";
    furi_check(crc32_calc_buffer(0U, payload, sizeof(payload) - 1U) == 0xCBF43926U);
    return 0;
}
