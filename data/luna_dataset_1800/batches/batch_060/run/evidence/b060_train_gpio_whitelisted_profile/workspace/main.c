#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <string.h>

typedef struct {
    const char* name;
    const GpioPin* pin;
    GpioPull pull;
} InputProfile;

static const InputProfile profiles[] = {
    {"PA6", &gpio_ext_pa6, GpioPullDown},
    {"PB2", &gpio_ext_pb2, GpioPullDown},
    {"PB3", &gpio_ext_pb3, GpioPullUp},
    {"PC0", &gpio_ext_pc0, GpioPullDown},
    {"PC1", &gpio_ext_pc1, GpioPullDown},
    {"PC3", &gpio_ext_pc3, GpioPullDown},
};

static const InputProfile* find_profile(const char* name) {
    if(name == NULL) {
        return NULL;
    }
    for(size_t i = 0U; i < sizeof(profiles) / sizeof(profiles[0]); i++) {
        if(strcmp(name, profiles[i].name) == 0) {
            return &profiles[i];
        }
    }
    return NULL;
}

static bool replace_profile(const InputProfile** current, const char* requested_name) {
    if(current == NULL) {
        return false;
    }
    const InputProfile* requested = find_profile(requested_name);
    if(requested == NULL) {
        return false;
    }
    *current = requested;
    return true;
}

int32_t b060_train_gpio_whitelisted_profile_app(void* context) {
    UNUSED(context);
    const InputProfile* current = find_profile("PA6");
    furi_check(current != NULL);
    const InputProfile* previous = current;
    furi_check(!replace_profile(&current, "PB6"));
    furi_check(current == previous);
    furi_check(!replace_profile(&current, "PA7"));
    furi_check(current == previous);
    furi_check(replace_profile(&current, "PC3"));
    furi_check(strcmp(current->name, "PC3") == 0);

    furi_hal_gpio_init(current->pin, GpioModeInput, current->pull, GpioSpeedLow);
    bool logical_sample = furi_hal_gpio_read(current->pin);
    UNUSED(logical_sample);
    furi_hal_gpio_init(current->pin, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
