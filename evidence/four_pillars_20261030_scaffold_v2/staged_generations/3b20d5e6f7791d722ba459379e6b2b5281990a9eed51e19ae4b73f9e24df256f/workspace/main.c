#include <furi.h>
#include <furi_hal_events.h>

int32_t baseline_app(void* context) {
    (void)context;

    // Allocate event flags
    FuriEventFlags* event_flags = furi_event_flags_alloc();
    furi_check(event_flags);

    // Set bits 1 and 4
    furi_event_flags_set(event_flags, (1 << 1) | (1 << 4));

    // Perform zero-time wait-any on bits 1 and 2 with default clearing
    // furi_event_flags_wait_any returns the flags that were set before clearing
    uint32_t returned_flags = furi_event_flags_wait_any(event_flags, (1 << 1) | (1 << 2), 0);

    // Require the returned pre-clear flags to include bit 1
    furi_check((returned_flags & (1 << 1)) != 0);

    // Verify bit 1 was consumed while unrelated bit 4 remains
    uint32_t current_flags = furi_event_flags_get(event_flags);
    furi_check((current_flags & (1 << 1)) == 0); // Bit 1 should be cleared
    furi_check((current_flags & (1 << 4)) != 0); // Bit 4 should remain

    // Free
    furi_event_flags_free(event_flags);

    return 0;
}
