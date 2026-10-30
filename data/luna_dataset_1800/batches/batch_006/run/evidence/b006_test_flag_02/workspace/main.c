#include <furi.h>
#include <furi/core/event_flag.h>

int32_t b006_test_flag_02_main(void* context) {
    UNUSED(context);
    const uint32_t A = 1U, B = 2U, C = 4U; FuriEventFlag* f = furi_event_flag_alloc(); furi_check(f);
    furi_check(furi_event_flag_set(f, A | B | C) == (A | B | C));
    uint32_t got = furi_event_flag_wait(f, A | B, FuriFlagWaitAll | FuriFlagNoClear, 0U);
    furi_check(got == (A | B | C)); furi_check(furi_event_flag_get(f) == (A | B | C)); furi_event_flag_free(f);
    return 0;
}
