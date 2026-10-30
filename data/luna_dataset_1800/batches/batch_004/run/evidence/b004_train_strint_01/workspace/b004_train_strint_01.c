#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b004_train_strint_01_app(void* p) {
    UNUSED(p);
    const char text[] = "18446744073709551615";
    uint64_t value = 0U; char* end = NULL;
    furi_check(strint_to_uint64(text, &end, &value, 10U) == StrintParseNoError);
    furi_check(value == UINT64_MAX);
    furi_check(end == text + sizeof(text) - 1U);
    return 0;
}
