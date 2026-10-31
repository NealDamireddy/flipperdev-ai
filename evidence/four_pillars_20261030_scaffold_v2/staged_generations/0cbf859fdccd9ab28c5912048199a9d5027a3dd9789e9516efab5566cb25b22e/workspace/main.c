#include <furi.h>

int32_t b001_test_eventflag_01_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f = furi_event_flag_alloc();
    furi_check(f);
    const uint32_t b1 = 1U << 1U, b2 = 1U << 2U, b4 = 1U << 4U;
    furi_check(furi_event_flag_set(f, b1 | b4) == (b1 | b4));
    uint32_t got = furi_event_flag_wait(f, b1 | b2, FuriFlagWaitAny, 0U);
    furi_check((got & (b1 | b2)) == b1);
    furi_check(furi_event_flag_get(f) == b4);
    furi_event_flag_free(f);
    return 0;
}
