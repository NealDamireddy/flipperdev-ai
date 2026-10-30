#include <furi.h>
#include <datetime/datetime.h>
#include <stdint.h>

int32_t b062_val_datetime_last_friday_01_app(void* context) {
    UNUSED(context);
    static const uint8_t months[4] = {1U, 2U, 3U, 4U};
    static const uint8_t expected_days[4] = {28U, 25U, 31U, 28U};
    static const uint8_t expected_months[4] = {1U, 2U, 3U, 4U};
    for(size_t i = 0U; i < sizeof(months) / sizeof(months[0]); i++) {
        const uint8_t month = months[i];
        const uint8_t month_days = datetime_get_days_per_month(datetime_is_leap_year(2028U), month);
        DateTime month_end = {
            .hour = 9U,
            .minute = 30U,
            .second = 0U,
            .day = month_days,
            .month = month,
            .year = 2028U,
            .weekday = 1U,
        };
        uint32_t timestamp = datetime_datetime_to_timestamp(&month_end);
        DateTime result;
        datetime_timestamp_to_datetime(timestamp, &result);
        while(result.weekday != 5U) {
            furi_check(timestamp >= 86400U);
            timestamp -= 86400U;
            datetime_timestamp_to_datetime(timestamp, &result);
        }
        furi_check(result.year == 2028U);
        furi_check(result.month == expected_months[i]);
        furi_check(result.day == expected_days[i]);
        furi_check(result.weekday == 5U);
        furi_check(result.hour == 9U && result.minute == 30U && result.second == 0U);
    }
    return 0;
}
