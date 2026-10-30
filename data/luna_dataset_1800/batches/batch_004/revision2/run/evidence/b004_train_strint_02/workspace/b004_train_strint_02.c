#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b004_train_strint_02_app(void* p) {
    UNUSED(p);
    const char valid[] = "65535";
    uint16_t small = 0U; char* end = NULL;
    furi_check(strint_to_uint16(valid, &end, &small, 10U) == StrintParseNoError);
    furi_check(small == UINT16_MAX && end == valid + 5);
    const char overflow[] = "65536";
    small = 9U; end = (char*)overflow;
    furi_check(strint_to_uint16(overflow, &end, &small, 10U) == StrintParseOverflowError);
    furi_check(small == 9U && end == overflow);
    return 0;
}
