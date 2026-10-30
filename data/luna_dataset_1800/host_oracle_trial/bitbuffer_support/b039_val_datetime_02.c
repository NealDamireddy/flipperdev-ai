#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
int32_t b039_val_datetime_02_app(void* context) {
    UNUSED(context);
    static const uint8_t expected_days[5] = {31U,29U,31U,30U,31U};
    const bool leap = datetime_is_leap_year(2028U);
    furi_check(leap && datetime_get_days_per_year(2028U) == 366U);
    for(uint8_t month = 1U; month <= 5U; ++month) {
        const uint8_t month_length = datetime_get_days_per_month(leap, month);
        const uint8_t due_day = month_length < 31U ? month_length : 31U;
        furi_check(due_day == expected_days[month - 1U]);
        DateTime due = {.hour=17U,.minute=45U,.second=0U,.day=due_day,.month=month,.year=2028U,.weekday=1U};
        furi_check(datetime_validate_datetime(&due));
        const uint32_t timestamp = datetime_datetime_to_timestamp(&due);
        DateTime round_trip = {0};
        datetime_timestamp_to_datetime(timestamp, &round_trip);
        furi_check(round_trip.year == 2028U && round_trip.month == month && round_trip.day == due_day);
        furi_check(round_trip.hour == 17U && round_trip.minute == 45U && round_trip.second == 0U);
    }
    return 0;
}