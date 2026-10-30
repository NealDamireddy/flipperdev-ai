#include <furi.h>
#include <datetime/datetime.h>
#include <stdint.h>

static bool is_fixed_holiday(const DateTime* date) {
    return (date->year == 2026U && date->month == 12U && date->day == 25U) ||
           (date->year == 2026U && date->month == 12U && date->day == 29U);
}

int32_t b072_val_datetime_business_day_holiday_walk_01_app(void* context) {
    (void)context;
    DateTime start = {
        .hour = 9U, .minute = 0U, .second = 0U, .day = 24U, .month = 12U, .year = 2026U, .weekday = 1U,
    };
    uint32_t timestamp = datetime_datetime_to_timestamp(&start);
    uint8_t remaining = 3U;
    DateTime accepted[3] = {{0}};
    size_t accepted_count = 0U;
    for(size_t step = 0U; step < 14U && remaining > 0U; step++) {
        timestamp += 86400U;
        DateTime candidate;
        datetime_timestamp_to_datetime(timestamp, &candidate);
        if(candidate.weekday <= 5U && !is_fixed_holiday(&candidate)) {
            furi_check(accepted_count < 3U);
            accepted[accepted_count++] = candidate;
            remaining--;
        }
    }
    furi_check(remaining == 0U);
    furi_check(accepted_count == 3U);
    furi_check(accepted[0].year == 2026U && accepted[0].month == 12U && accepted[0].day == 28U);
    furi_check(accepted[1].year == 2026U && accepted[1].month == 12U && accepted[1].day == 30U);
    furi_check(accepted[2].year == 2026U && accepted[2].month == 12U && accepted[2].day == 31U);
    for(size_t index = 0U; index < 3U; index++) {
        furi_check(accepted[index].hour == 9U && accepted[index].minute == 0U && accepted[index].second == 0U);
    }
    furi_check(accepted[2].weekday == 4U);
    return 0;
}
