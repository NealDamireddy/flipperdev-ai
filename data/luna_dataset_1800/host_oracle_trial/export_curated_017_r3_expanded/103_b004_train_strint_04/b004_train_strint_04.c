#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b004_train_strint_04_app(void* p) {
    UNUSED(p);
    const char text[] = "-8";
    uint32_t value = 123U; char* end = (char*)text;
    furi_check(strint_to_uint32(text, &end, &value, 10U) == StrintParseSignError);
    furi_check(value == 123U && end == text);
    return 0;
}
