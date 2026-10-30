#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_04_app(void* p) {
    UNUSED(p);
    const char input[] = "  -23ms";
    int32_t value = 0; char* end = NULL;
    furi_check(strint_to_int32(input, &end, &value, 10U) == StrintParseNoError);
    furi_check(value == -23);
    furi_check(end == input + 5);
    return 0;
}
