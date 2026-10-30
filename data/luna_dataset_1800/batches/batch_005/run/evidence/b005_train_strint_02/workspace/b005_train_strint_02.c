#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_strint_02_app(void* p) {
    UNUSED(p);
    const char record[] = "0x2A,0755,0b11";
    const char* cursor = record; uint32_t total = 0U; size_t fields = 0U;
    while(*cursor) {
        char* end = NULL; uint32_t value = 0U;
        furi_check(strint_to_uint32(cursor, &end, &value, 0U) == StrintParseNoError);
        furi_check(end > cursor && (*end == ',' || *end == '\0'));
        total += value; fields++;
        cursor = (*end == ',') ? end + 1 : end;
    }
    furi_check(fields == 3U && total == 538U);
    return 0;
}
