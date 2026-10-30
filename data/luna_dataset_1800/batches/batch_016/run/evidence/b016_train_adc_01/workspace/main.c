#include <furi.h>
#include <furi_hal_adc.h>

#define TAG "AdcWorkflow"

int32_t b016_train_adc_01_main(void* context) {
    UNUSED(context);
    FuriHalAdcHandle* handle = furi_hal_adc_acquire();
    if(!handle) return 1;
    furi_hal_adc_configure_ex(
        handle, FuriHalAdcScale2048, FuriHalAdcClockSync16,
        FuriHalAdcOversample16, FuriHalAdcSamplingtime640_5);
    const uint16_t raw_temperature = furi_hal_adc_read(handle, FuriHalAdcChannelTEMPSENSOR);
    const float temperature_c = furi_hal_adc_convert_temp(handle, raw_temperature);
    FURI_LOG_I(TAG, "On-die temperature: %.2f C", (double)temperature_c);
    furi_hal_adc_release(handle);
    return 0;
}
