#include <furi.h>
#include <datetime/datetime.h>
#include <stdint.h>

int32_t b066_val_datetime_holiday_business_day_add_01_app(void* context) {
    (void)context;
    static const DateTime holidays[3] = {
        {.hour = 0U, .minute = 0U, .second = 0U, .day = 25U, .month = 12U, .year = 2028U, .weekday = 1U},
        {.hour = 0U, .minute = 0U, .second = 0U, .day = 29U, .month = 12U, .year = 2028U, .weekday = 1U},
        {.hour = 0U, .minute = 0U, .second = 0U, .day = 1U, .month = 1U, .year = 2029U, .weekday = 1U},
    };
    DateTime start = {.hour = 16U, .minute = 0U, .second = 0U, .day = 22U, .month = 12U, .year = 2028U, .weekday = 5U};
    uint32_t cursor = datetime_datetime_to_timestamp(&start);
    uint8_t added = 0U;
    while(added < 5U) {
        furi_check(cursor <= UINT32_MAX - 86400U);
        cursor += 86400U;
        DateTime day;
        datetime_timestamp_to_datetime(cursor, &day);
        bool holiday = false;
        for(size_t i = 0U; i < sizeof(holidays) / sizeof(holidays[0]); i++) {
            if(day.day == holidays[i].day && day.month == holidays[i].month && day.year == holidays[i].year) {
                holiday = true;
            }
        }
        if(day.weekday >= 1U && day.weekday <= 5U && !holiday) {
            added++;
        }
    }
    DateTime result;
    datetime_timestamp_to_datetime(cursor, &result);
    furi_check(result.year == 2029U && result.month == 1U && result.day == 3U);
    furi_check(result.weekday == 3U && result.hour == 16U && result.minute == 0U && result.second == 0U);
    return 0;
}
