#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

typedef enum {
    InputModeIdle,
    InputModeConfigure,
    InputModeCapture,
    InputModeReview,
} InputMode;

static InputMode select_mode(bool first, bool second) {
    uint8_t code = 0U;
    if(first) {
        code |= 2U;
    }
    if(second) {
        code |= 1U;
    }
    switch(code) {
    case 0U:
        return InputModeIdle;
    case 1U:
        return InputModeConfigure;
    case 2U:
        return InputModeCapture;
    default:
        return InputModeReview;
    }
}

int32_t b060_train_gpio_two_pin_mode_selector_app(void* context) {
    UNUSED(context);
    furi_check(select_mode(false, false) == InputModeIdle);
    furi_check(select_mode(false, true) == InputModeConfigure);
    furi_check(select_mode(true, false) == InputModeCapture);
    furi_check(select_mode(true, true) == InputModeReview);

    furi_hal_gpio_init(&gpio_ext_pc1, GpioModeInput, GpioPullDown, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pc3, GpioModeInput, GpioPullDown, GpioSpeedLow);
    InputMode selected = select_mode(
        furi_hal_gpio_read(&gpio_ext_pc1), furi_hal_gpio_read(&gpio_ext_pc3));
    UNUSED(selected);
    furi_hal_gpio_init(&gpio_ext_pc3, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pc1, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
