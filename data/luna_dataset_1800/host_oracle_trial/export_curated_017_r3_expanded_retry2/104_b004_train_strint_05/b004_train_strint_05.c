#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b004_train_strint_05_app(void* p) {
    UNUSED(p);
    const char text[] = "-5000000000";
    int64_t value = 0; char* end = NULL;
    furi_check(strint_to_int64(text, &end, &value, 10U) == StrintParseNoError);
    furi_check(value == INT64_C(-5000000000));
    furi_check(end == text + sizeof(text) - 1U);
    return 0;
}
