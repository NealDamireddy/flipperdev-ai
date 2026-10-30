#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_02_app(void* p) {
    UNUSED(p);
    const uint32_t before = 0x13579BDFU;
    furi_check(crc32_calc_buffer(before, NULL, 0U) == before);
    return 0;
}
