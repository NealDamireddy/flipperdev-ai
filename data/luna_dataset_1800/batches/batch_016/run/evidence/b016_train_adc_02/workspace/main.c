#include <furi.h>
#include <furi_hal_adc.h>

#define TAG "AdcWorkflow"

int32_t b016_train_adc_02_main(void* context) {
    UNUSED(context);
    FuriHalAdcHandle* handle = furi_hal_adc_acquire();
    if(!handle) return 1;
    furi_hal_adc_configure_ex(
        handle, FuriHalAdcScale2048, FuriHalAdcClockSync16,
        FuriHalAdcOversample16, FuriHalAdcSamplingtime640_5);
    const uint16_t raw_vbat = furi_hal_adc_read(handle, FuriHalAdcChannelVBAT);
    const float battery_mv = furi_hal_adc_convert_vbat(handle, raw_vbat);
    FURI_LOG_I(TAG, "VBAT: %.1f mV", (double)battery_mv);
    furi_hal_adc_release(handle);
    return 0;
}
