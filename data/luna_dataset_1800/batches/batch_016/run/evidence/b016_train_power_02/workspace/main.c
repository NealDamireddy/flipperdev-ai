#include <furi.h>
#include <furi_hal_power.h>
#include <stdint.h>

#define TAG "Capacity"

int32_t b016_train_power_02_main(void* context) {
    UNUSED(context);
    const uint32_t remaining = furi_hal_power_get_battery_remaining_capacity();
    const uint32_t full = furi_hal_power_get_battery_full_capacity();
    const uint32_t design = furi_hal_power_get_battery_design_capacity();
    FURI_LOG_I(TAG, "Remaining: %lu mAh", (unsigned long)remaining);
    FURI_LOG_I(TAG, "Full: %lu mAh", (unsigned long)full);
    FURI_LOG_I(TAG, "Design: %lu mAh", (unsigned long)design);
    if(full == 0U) {
        FURI_LOG_W(TAG, "Remaining/full ratio unavailable: full capacity is zero");
    } else {
        const uint64_t scaled = (uint64_t)remaining * 100U;
        const uint64_t ratio_pct = scaled / full;
        FURI_LOG_I(TAG, "Capacity-derived remaining/full ratio: %llu%%", (unsigned long long)ratio_pct);
    }
    FURI_LOG_I(TAG, "This capacity ratio is distinct from predicted gauge percent");
    return 0;
}
