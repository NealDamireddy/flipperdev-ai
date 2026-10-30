#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_02_app(void* p) {
    UNUSED(p);
    const char input[] = "0b1010x";
    uint32_t value = 0U; char* end = NULL;
    furi_check(strint_to_uint32(input, &end, &value, 0U) == StrintParseNoError);
    furi_check(value == 10U);
    furi_check(end == input + 6);
    return 0;
}
