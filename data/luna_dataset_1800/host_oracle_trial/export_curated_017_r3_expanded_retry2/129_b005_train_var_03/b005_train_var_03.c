#include <furi.h>
#include <lib/toolbox/crc32_calc.h>
#include <lib/toolbox/varint.h>

int32_t b005_train_var_03_app(void* p) {
    UNUSED(p);
    uint8_t frame[10] = {0U}; size_t used = 0U;
    used += varint_int32_pack(-1234, frame + used);
    used += varint_uint32_pack(513U, frame + used);
    furi_check(used == 4U);
    uint32_t checksum = crc32_calc_buffer(0U, frame, used);
    int32_t reading = 0; uint32_t sequence = 0U; size_t cursor = 0U;
    size_t n = varint_int32_unpack(&reading, frame + cursor, used - cursor); cursor += n;
    n = varint_uint32_unpack(&sequence, frame + cursor, used - cursor); cursor += n;
    furi_check(cursor == used && reading == -1234 && sequence == 513U);
    furi_check(checksum == crc32_calc_buffer(0U, frame, cursor));
    return 0;
}
