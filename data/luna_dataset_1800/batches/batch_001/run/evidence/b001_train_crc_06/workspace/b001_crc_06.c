#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_06_app(void* p) {
    UNUSED(p);
    const uint8_t bytes[] = {1U, 2U, 3U, 4U, 5U};
    uint32_t crc = crc32_calc_buffer(0U, bytes, 4U);
    crc = crc32_calc_buffer(crc, bytes + 4U, 1U);
    furi_check(crc == crc32_calc_buffer(0U, bytes, sizeof(bytes)));
    return 0;
}
