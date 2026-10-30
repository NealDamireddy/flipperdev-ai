#include <furi.h>
#include <furi_hal_power.h>

#define TAG "BatteryStatus"

int32_t b016_train_power_01_main(void* context) {
    UNUSED(context);
    const bool gauge_ok = furi_hal_power_gauge_is_ok();
    const uint8_t remaining_pct = furi_hal_power_get_pct();
    const uint8_t health_pct = furi_hal_power_get_bat_health_pct();
    const bool charging = furi_hal_power_is_charging();
    const bool charge_done = furi_hal_power_is_charging_done();
    FURI_LOG_I(TAG, "Gauge health: %s", gauge_ok ? "ok" : "not ok");
    FURI_LOG_I(TAG, "Predicted remaining charge: %u%%", (unsigned)remaining_pct);
    FURI_LOG_I(TAG, "Battery health: %u%%", (unsigned)health_pct);
    FURI_LOG_I(TAG, "Charging: %s", charging ? "yes" : "no");
    FURI_LOG_I(TAG, "Charge complete: %s", charge_done ? "yes" : "no");
    return 0;
}
