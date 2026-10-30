#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_04_app(void* p) {
    UNUSED(p);
    const uint8_t bytes[] = {0x00U, 0x80U, 0xFFU};
    uint32_t crc = crc32_calc_buffer(0U, bytes, sizeof(bytes));
    furi_check(crc == crc32_calc_buffer(0U, bytes, 3U));
    furi_check(crc != crc32_calc_buffer(0U, bytes, 1U));
    return 0;
}
