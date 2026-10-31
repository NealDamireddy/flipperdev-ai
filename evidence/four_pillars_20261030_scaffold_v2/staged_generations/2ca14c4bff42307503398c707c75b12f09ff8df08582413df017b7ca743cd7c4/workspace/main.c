#include <furi.h>
#include <furi/core/event_flag.h>

int32_t baseline_app(void* context) {
    FuriEventFlag* flags = furi_event_flag_alloc();
    furi_event_flag_set(flags, (1U << 1) | (1U << 4), FuriEventFlagSet);

    uint32_t result = furi_event_flag_wait(
        flags,
        (1U << 1) | (1U << 2),
        FuriEventFlagWaitAny | FuriEventFlagWaitClear,
        0);

    furi_check(result & (1U << 1));
    furi_check(!(result & (1U << 2)));

    uint32_t current = furi_event_flag_get(flags);
    furi_check(!(current & (1U << 1)));
    furi_check(current & (1U << 4));

    furi_event_flag_free(flags);
    return 0;
}
