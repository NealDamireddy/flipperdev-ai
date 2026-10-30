#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b011_val_datetime_01_main(void* context) {
    UNUSED(context);
    furi_check(!datetime_is_leap_year(1900U) && datetime_get_days_per_year(1900U) == 365U);
    furi_check(datetime_is_leap_year(2000U) && datetime_get_days_per_year(2000U) == 366U);
    furi_check(!datetime_is_leap_year(2100U) && datetime_get_days_per_year(2100U) == 365U);
    furi_check(datetime_is_leap_year(2024U) && datetime_get_days_per_year(2024U) == 366U);
    return 0;
}
