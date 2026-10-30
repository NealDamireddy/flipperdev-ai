#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b004_train_strint_03_app(void* p) {
    UNUSED(p);
    const char text[] = "0755";
    uint32_t value = 0U; char* end = NULL;
    furi_check(strint_to_uint32(text, &end, &value, 0U) == StrintParseNoError);
    furi_check(value == 493U);
    furi_check(end == text + 4);
    return 0;
}
