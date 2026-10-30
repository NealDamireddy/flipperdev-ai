#include <furi.h>
#include <lib/toolbox/manchester_encoder.h>
#include <lib/toolbox/manchester_decoder.h>


int32_t b007_test_manchester_04_main(void* context) {
    UNUSED(context);
    ManchesterState next; bool data = false;
    bool got = manchester_advance(ManchesterStateStart1, ManchesterEventShortLow, &next, &data);
    furi_check(got && next == ManchesterStateMid1 && data);
    data = true; got = manchester_advance(ManchesterStateMid1, ManchesterEventLongHigh, &next, &data);
    furi_check(got && next == ManchesterStateMid0 && !data);
    return 0;
}
