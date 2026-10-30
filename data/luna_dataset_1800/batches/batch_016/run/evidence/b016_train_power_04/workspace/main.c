#include <furi.h>
#include <furi_hal_power.h>

#define TAG "PowerInputs"

int32_t b016_train_power_04_main(void* context) {
    UNUSED(context);
    const float usb_voltage = furi_hal_power_get_usb_voltage();
    const float battery_voltage = furi_hal_power_get_battery_voltage(FuriHalPowerICFuelGauge);
    const float charge_limit = furi_hal_power_get_battery_charge_voltage_limit();
    FURI_LOG_I(TAG, "USB input voltage: %.3f V", (double)usb_voltage);
    FURI_LOG_I(TAG, "Fuel gauge battery voltage: %.3f V", (double)battery_voltage);
    FURI_LOG_I(TAG, "Configured charge-voltage limit: %.3f V", (double)charge_limit);
    return 0;
}
