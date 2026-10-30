#include <furi.h>
#include <lib/toolbox/manchester_decoder.h>

int32_t b013_test_manchester_01_main(void* context) {
    UNUSED(context);
    ManchesterState next = ManchesterStateStart0;
    bool data = true;
    furi_check(!manchester_advance(ManchesterStateStart0, ManchesterEventReset, &next, &data));
    furi_check(next == ManchesterStateMid1 && data);
    furi_check(manchester_advance(next, ManchesterEventLongHigh, &next, &data));
    furi_check(next == ManchesterStateMid0 && !data);
    return 0;
}
