#include <furi.h>
#include <furi_hal_rtc.h>

#define TAG "RtcFlags"

int32_t b016_train_rtc_03_main(void* context) {
    UNUSED(context);
    const bool debug = furi_hal_rtc_is_flag_set(FuriHalRtcFlagDebug);
    const bool storage_internal = furi_hal_rtc_is_flag_set(FuriHalRtcFlagStorageFormatInternal);
    const bool c2_update = furi_hal_rtc_is_flag_set(FuriHalRtcFlagC2Update);
    const bool hand_orient = furi_hal_rtc_is_flag_set(FuriHalRtcFlagHandOrient);
    const bool legacy_sleep = furi_hal_rtc_is_flag_set(FuriHalRtcFlagLegacySleep);
    const bool stealth_mode = furi_hal_rtc_is_flag_set(FuriHalRtcFlagStealthMode);
    const bool random_filename = furi_hal_rtc_is_flag_set(FuriHalRtcFlagRandomFilename);
    FURI_LOG_I(TAG, "Debug: %s", debug ? "set" : "clear");
    FURI_LOG_I(TAG, "Storage format internal: %s", storage_internal ? "set" : "clear");
    FURI_LOG_I(TAG, "C2 update: %s", c2_update ? "set" : "clear");
    FURI_LOG_I(TAG, "Hand orientation: %s", hand_orient ? "set" : "clear");
    FURI_LOG_I(TAG, "Legacy sleep: %s", legacy_sleep ? "set" : "clear");
    FURI_LOG_I(TAG, "Stealth mode: %s", stealth_mode ? "set" : "clear");
    FURI_LOG_I(TAG, "Random filename: %s", random_filename ? "set" : "clear");
    return 0;
}
