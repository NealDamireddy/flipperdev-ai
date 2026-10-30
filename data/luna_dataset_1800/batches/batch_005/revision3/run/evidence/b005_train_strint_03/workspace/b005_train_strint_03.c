#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b005_train_strint_03_app(void* p) {
    UNUSED(p);
    const char record[] = "9,4294967296,4";
    const char* cursor = record; uint32_t total = 0U; size_t committed = 0U;
    char* end = NULL; uint32_t first = 0U;
    furi_check(strint_to_uint32(cursor, &end, &first, 10U) == StrintParseNoError);
    furi_check(*end == ','); total += first; committed++;
    cursor = end + 1;
    uint32_t sentinel = 77U; end = (char*)cursor;
    furi_check(strint_to_uint32(cursor, &end, &sentinel, 10U) == StrintParseOverflowError);
    furi_check(total == 9U && committed == 1U && sentinel == 77U && end == cursor);
    return 0;
}
