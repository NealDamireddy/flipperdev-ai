#include <furi.h>
#include <lib/toolbox/crc32_calc.h>

int32_t b001_crc_05_app(void* p) {
    UNUSED(p);
    const char bytes[] = "abc";
    uint32_t a = crc32_calc_buffer(0U, bytes, 3U);
    uint32_t b = crc32_calc_buffer(1U, bytes, 3U);
    furi_check(a != b);
    return 0;
}
