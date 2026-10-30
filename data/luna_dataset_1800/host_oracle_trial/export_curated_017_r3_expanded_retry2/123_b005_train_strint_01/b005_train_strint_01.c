#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_strint_01_app(void* p) {
    UNUSED(p);
    const char record[] = "12,-3,9";
    const char* cursor = record;
    int32_t total = 0; size_t count = 0U;
    while(*cursor) {
        char* end = NULL; int32_t value = 0;
        furi_check(strint_to_int32(cursor, &end, &value, 10U) == StrintParseNoError);
        furi_check(end > cursor && (*end == ',' || *end == '\0'));
        total += value; count++;
        cursor = (*end == ',') ? end + 1 : end;
    }
    furi_check(count == 3U && total == 18);
    return 0;
}
