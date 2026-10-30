#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b015_val_datetime_02_main(void* context) {
    UNUSED(context);
    DateTime start = {.hour=8U, .minute=15U, .second=0U, .day=28U, .month=1U, .year=2027U, .weekday=1U};
    uint32_t first = datetime_datetime_to_timestamp(&start);
    uint8_t expected_weekday = 4U;
    for(uint32_t day = 0U; day < 8U; day++) {
        DateTime entry = {0};
        datetime_timestamp_to_datetime(first + day * 86400U, &entry);
        furi_check(entry.weekday == expected_weekday);
        furi_check(entry.hour == 8U && entry.minute == 15U && entry.second == 0U);
        expected_weekday = expected_weekday == 7U ? 1U : expected_weekday + 1U;
        if(day == 4U) furi_check(entry.year == 2027U && entry.month == 2U && entry.day == 1U);
    }
    return 0;
}
