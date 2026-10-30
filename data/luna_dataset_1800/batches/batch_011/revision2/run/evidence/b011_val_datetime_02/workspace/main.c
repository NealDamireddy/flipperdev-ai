#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b011_val_datetime_02_main(void* context) {
    UNUSED(context);
    furi_check(datetime_get_days_per_month(false, 2U) == 28U);
    furi_check(datetime_get_days_per_month(true, 2U) == 29U);
    furi_check(datetime_get_days_per_month(false, 4U) == 30U);
    furi_check(datetime_get_days_per_month(true, 4U) == 30U);
    return 0;
}
