#include <furi.h>
#include <furi_hal_power.h>

#define TAG "PowerSources"

static void log_source(const char* label, FuriHalPowerIC ic) {
    const float voltage = furi_hal_power_get_battery_voltage(ic);
    const float current = furi_hal_power_get_battery_current(ic);
    const float temperature = furi_hal_power_get_battery_temperature(ic);
    FURI_LOG_I(TAG, "%s voltage: %.3f V", label, (double)voltage);
    FURI_LOG_I(TAG, "%s current: %.3f A", label, (double)current);
    FURI_LOG_I(TAG, "%s temperature: %.2f C", label, (double)temperature);
}

int32_t b016_train_power_03_main(void* context) {
    UNUSED(context);
    log_source("Charger IC", FuriHalPowerICCharger);
    log_source("Fuel gauge IC", FuriHalPowerICFuelGauge);
    return 0;
}
