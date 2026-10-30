#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_01_app(void* p) {
    UNUSED(p);
    const char input[] = "0x2A";
    uint32_t value = 0U; char* end = NULL;
    furi_check(strint_to_uint32(input, &end, &value, 0U) == StrintParseNoError);
    furi_check(value == 42U);
    furi_check(end == input + 4);
    return 0;
}
