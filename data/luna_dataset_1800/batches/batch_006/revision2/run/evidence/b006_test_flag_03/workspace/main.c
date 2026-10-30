#include <furi.h>
#include <furi/core/event_flag.h>

int32_t b006_test_flag_03_main(void* context) {
    UNUSED(context);
    const uint32_t A = 1U, B = 2U, C = 4U; FuriEventFlag* f = furi_event_flag_alloc(); furi_check(f);
    furi_check(furi_event_flag_set(f, A | C) == (A | C));
    uint32_t first = furi_event_flag_wait(f, A | B, FuriFlagWaitAny | FuriFlagNoClear, 0U);
    uint32_t second = furi_event_flag_wait(f, A | B, FuriFlagWaitAny | FuriFlagNoClear, 0U);
    furi_check(first == (A | C) && second == first && furi_event_flag_get(f) == (A | C)); furi_event_flag_free(f);
    return 0;
}
