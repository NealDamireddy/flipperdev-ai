#include <furi.h>
#include <furi/core/event_flag.h>

int32_t b006_test_flag_04_main(void* context) {
    UNUSED(context);
    const uint32_t A = 1U, B = 2U, C = 4U; FuriEventFlag* f = furi_event_flag_alloc(); furi_check(f);
    furi_check(furi_event_flag_set(f, A | B) == (A | B));
    uint32_t result = furi_event_flag_set(f, B | C);
    furi_check(result == (A | B | C) && furi_event_flag_get(f) == (A | B | C)); furi_event_flag_free(f);
    return 0;
}
