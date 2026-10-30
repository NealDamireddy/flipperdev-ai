#include <furi.h>
#include <furi_hal_adc.h>

#define TAG "AdcWorkflow"

int32_t b016_train_adc_03_main(void* context) {
    UNUSED(context);
    FuriHalAdcHandle* handle = furi_hal_adc_acquire();
    if(!handle) return 1;
    furi_hal_adc_configure_ex(
        handle, FuriHalAdcScale2048, FuriHalAdcClockSync16,
        FuriHalAdcOversample16, FuriHalAdcSamplingtime640_5);
    const uint16_t raw_reference = furi_hal_adc_read(handle, FuriHalAdcChannelVREFINT);
    const float reference_mv = furi_hal_adc_convert_vref(handle, raw_reference);
    FURI_LOG_I(TAG, "VREFINT converted reference: %.1f mV", (double)reference_mv);
    furi_hal_adc_release(handle);
    return 0;
}
