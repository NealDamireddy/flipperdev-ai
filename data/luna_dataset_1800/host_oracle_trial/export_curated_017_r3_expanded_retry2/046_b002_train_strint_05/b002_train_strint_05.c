#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_05_app(void* p) {
    UNUSED(p);
    const char input[] = "  xyz";
    uint32_t value = 0x12345678U; char* end = (char*)input;
    furi_check(strint_to_uint32(input, &end, &value, 10U) == StrintParseAbsentError);
    furi_check(value == 0x12345678U);
    furi_check(end == input);
    return 0;
}
