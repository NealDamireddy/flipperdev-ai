#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
int32_t b039_val_datetime_01_app(void* context) {
    UNUSED(context);
    DateTime start = {.hour=9U,.minute=30U,.second=0U,.day=29U,.month=1U,.year=2027U,.weekday=5U};
    uint32_t cursor = datetime_datetime_to_timestamp(&start);
    static const uint8_t expected_month[6] = {1U,2U,2U,2U,2U,2U};
    static const uint8_t expected_day[6] = {29U,1U,2U,3U,4U,5U};
    static const uint8_t expected_weekday[6] = {5U,1U,2U,3U,4U,5U};
    size_t emitted = 0;
    while(emitted < 6U) {
        DateTime candidate = {0};
        datetime_timestamp_to_datetime(cursor, &candidate);
        if(candidate.weekday >= 1U && candidate.weekday <= 5U) {
            furi_check(candidate.month == expected_month[emitted]);
            furi_check(candidate.day == expected_day[emitted]);
            furi_check(candidate.weekday == expected_weekday[emitted]);
            furi_check(candidate.hour == 9U && candidate.minute == 30U && candidate.second == 0U);
            ++emitted;
        }
        cursor += 86400U;
    }
    return 0;
}