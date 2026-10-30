#include <furi.h>
#include <lib/toolbox/strint.h>
#include <limits.h>

int32_t b002_train_strint_06_app(void* p) {
    UNUSED(p);
    const char input[] = "4294967296!";
    uint32_t value = 17U; char* end = (char*)input;
    furi_check(strint_to_uint32(input, &end, &value, 10U) == StrintParseOverflowError);
    furi_check(value == 17U);
    furi_check(end == input);
    return 0;
}
