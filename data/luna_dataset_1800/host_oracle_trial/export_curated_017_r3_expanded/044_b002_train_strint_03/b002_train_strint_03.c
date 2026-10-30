#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_03_app(void* p) {
    UNUSED(p);
    const char input[] = "7F!tail";
    uint32_t value = 0U; char* end = NULL;
    furi_check(strint_to_uint32(input, &end, &value, 16U) == StrintParseNoError);
    furi_check(value == 127U);
    furi_check(end == input + 2);
    return 0;
}
