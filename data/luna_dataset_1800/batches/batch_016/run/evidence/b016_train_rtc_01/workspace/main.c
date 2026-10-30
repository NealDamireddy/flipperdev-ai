#include <furi.h>
#include <furi_hal_rtc.h>

#define TAG "RtcBootDiag"

static const char* boot_label(FuriHalRtcBootMode mode) {
    switch(mode) {
    case FuriHalRtcBootModeNormal: return "normal";
    case FuriHalRtcBootModeDfu: return "DFU";
    case FuriHalRtcBootModePreUpdate: return "pre-update";
    case FuriHalRtcBootModeUpdate: return "update";
    case FuriHalRtcBootModePostUpdate: return "post-update";
    default: return "unknown";
    }
}

int32_t b016_train_rtc_01_main(void* context) {
    UNUSED(context);
    const FuriHalRtcBootMode mode = furi_hal_rtc_get_boot_mode();
    const uint32_t fault_data = furi_hal_rtc_get_fault_data();
    const uint32_t pin_failures = furi_hal_rtc_get_pin_fails();
    FURI_LOG_I(TAG, "Boot mode: %s", boot_label(mode));
    FURI_LOG_I(TAG, "Raw fault data: 0x%08lX", (unsigned long)fault_data);
    FURI_LOG_I(TAG, "PIN failure count: %lu", (unsigned long)pin_failures);
    return 0;
}
