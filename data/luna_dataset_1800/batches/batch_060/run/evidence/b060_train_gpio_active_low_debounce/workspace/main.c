#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

static bool resolve_stable_active_low(bool previous, bool first_raw, bool second_raw) {
    bool first_pressed = !first_raw;
    bool second_pressed = !second_raw;
    if(first_pressed == second_pressed) {
        return first_pressed;
    }
    return previous;
}

int32_t b060_train_gpio_active_low_debounce_app(void* context) {
    UNUSED(context);
    furi_check(resolve_stable_active_low(false, false, false));
    furi_check(!resolve_stable_active_low(true, true, true));
    furi_check(resolve_stable_active_low(true, false, true));

    bool stable_pressed = false;
    furi_hal_gpio_init(&gpio_ext_pb3, GpioModeInput, GpioPullUp, GpioSpeedLow);
    bool first_raw = furi_hal_gpio_read(&gpio_ext_pb3);
    furi_delay_ms(4U);
    bool second_raw = furi_hal_gpio_read(&gpio_ext_pb3);
    stable_pressed = resolve_stable_active_low(stable_pressed, first_raw, second_raw);
    UNUSED(stable_pressed);
    furi_hal_gpio_init(&gpio_ext_pb3, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
