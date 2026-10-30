#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

typedef struct {
    bool initialized;
    bool previous;
    uint32_t rising;
    uint32_t falling;
} EdgeSummary;

static void add_sample(EdgeSummary* summary, bool current) {
    if(summary == NULL) {
        return;
    }
    if(!summary->initialized) {
        summary->initialized = true;
        summary->previous = current;
        return;
    }
    if(current != summary->previous) {
        if(current && summary->rising < UINT32_MAX) {
            summary->rising++;
        }
        if(!current && summary->falling < UINT32_MAX) {
            summary->falling++;
        }
        summary->previous = current;
    }
}

int32_t b060_train_gpio_transition_summary_app(void* context) {
    UNUSED(context);
    const bool samples[] = {false, true, true, false, true};
    EdgeSummary synthetic = {0};
    for(size_t i = 0U; i < sizeof(samples) / sizeof(samples[0]); i++) {
        add_sample(&synthetic, samples[i]);
    }
    furi_check(synthetic.rising == 2U && synthetic.falling == 1U);
    add_sample(&synthetic, true);
    furi_check(synthetic.rising == 2U && synthetic.falling == 1U);
    EdgeSummary saturated = {.initialized = true, .previous = false, .rising = UINT32_MAX};
    add_sample(&saturated, true);
    furi_check(saturated.rising == UINT32_MAX);

    EdgeSummary live = {0};
    furi_hal_gpio_init(&gpio_ext_pc0, GpioModeInput, GpioPullDown, GpioSpeedLow);
    add_sample(&live, furi_hal_gpio_read(&gpio_ext_pc0));
    UNUSED(live.rising);
    UNUSED(live.falling);
    furi_hal_gpio_init(&gpio_ext_pc0, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
