#include <furi.h>
#include <furi_hal_rtc.h>

#define TAG "RtcHeapMode"

static const char* heap_mode_label(FuriHalRtcHeapTrackMode mode) {
    switch(mode) {
    case FuriHalRtcHeapTrackModeNone: return "None";
    case FuriHalRtcHeapTrackModeMain: return "Main thread";
    case FuriHalRtcHeapTrackModeTree: return "Main and child threads";
    case FuriHalRtcHeapTrackModeAll: return "All threads";
    default: return "unknown";
    }
}

int32_t b016_train_rtc_04_main(void* context) {
    UNUSED(context);
    const FuriHalRtcHeapTrackMode mode = furi_hal_rtc_get_heap_track_mode();
    FURI_LOG_I(TAG, "Stored heap-tracking mode: %s", heap_mode_label(mode));
    return 0;
}
