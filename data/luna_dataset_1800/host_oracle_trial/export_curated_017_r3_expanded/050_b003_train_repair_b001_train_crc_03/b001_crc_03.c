#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_03_app(void* p) {
    UNUSED(p);
    const char all[] = "packet:42";
    uint32_t chained = crc32_calc_buffer(0U, all, 4U);
    chained = crc32_calc_buffer(chained, all + 4U, sizeof(all) - 1U - 4U);
    furi_check(chained == crc32_calc_buffer(0U, all, sizeof(all) - 1U));
    return 0;
}
