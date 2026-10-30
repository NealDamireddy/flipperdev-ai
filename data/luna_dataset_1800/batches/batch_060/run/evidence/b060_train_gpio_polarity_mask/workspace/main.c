#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

static bool normalize_level(bool raw, bool active_low) {
    if(active_low) {
        return !raw;
    }
    return raw;
}

static uint8_t make_logical_mask(bool pa6_raw, bool pb2_raw) {
    uint8_t mask = 0U;
    if(normalize_level(pa6_raw, false)) {
        mask |= 1U;
    }
    if(normalize_level(pb2_raw, true)) {
        mask |= 2U;
    }
    return mask;
}

int32_t b060_train_gpio_polarity_mask_app(void* context) {
    UNUSED(context);
    furi_check(make_logical_mask(true, false) == 3U);
    furi_check(make_logical_mask(false, true) == 0U);
    furi_check(make_logical_mask(true, true) == 1U);

    furi_hal_gpio_init(&gpio_ext_pa6, GpioModeInput, GpioPullDown, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pb2, GpioModeInput, GpioPullUp, GpioSpeedLow);
    uint8_t current_mask = make_logical_mask(
        furi_hal_gpio_read(&gpio_ext_pa6), furi_hal_gpio_read(&gpio_ext_pb2));
    UNUSED(current_mask);
    furi_hal_gpio_init(&gpio_ext_pb2, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pa6, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
