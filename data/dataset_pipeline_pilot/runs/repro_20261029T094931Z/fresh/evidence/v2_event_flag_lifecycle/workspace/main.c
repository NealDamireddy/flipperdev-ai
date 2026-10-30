#include <furi.h>

int32_t event_flag_lifecycle_main(void* context) {
    UNUSED(context);
    const uint32_t requested = (1U << 0U) | (1U << 1U);
    const uint32_t remaining = 1U << 1U;
    FuriEventFlag* flags = furi_event_flag_alloc();
    furi_check(flags);
    furi_check(furi_event_flag_set(flags, requested) == requested);

    const uint32_t observed = furi_event_flag_wait(
        flags, requested, FuriFlagWaitAll | FuriFlagNoClear, 0U);
    furi_check(observed == requested);
    furi_check(furi_event_flag_get(flags) == requested);

    const uint32_t before_clear = furi_event_flag_clear(flags, 1U << 0U);
    furi_check(before_clear == requested);
    furi_check(furi_event_flag_get(flags) == remaining);
    furi_event_flag_free(flags);
    return 0;
}
