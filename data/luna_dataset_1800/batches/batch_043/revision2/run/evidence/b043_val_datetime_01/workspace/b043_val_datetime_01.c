#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
static bool collect_daily_range(uint32_t first, uint32_t last, DateTime* output, size_t capacity, size_t* count) {
    if(first > last || capacity < 2U) return false;
    DateTime staged[2] = {0};
    size_t used = 0U;
    uint32_t cursor = first;
    for(;;) {
        if(used >= 2U) return false;
        datetime_timestamp_to_datetime(cursor, &staged[used]);
        ++used;
        if(cursor == last) break;
        if(UINT32_MAX - cursor < 86400U) return false;
        const uint32_t next = cursor + 86400U;
        if(next > last) return false;
        cursor = next;
    }
    for(size_t i = 0; i < used; ++i) output[i] = staged[i];
    *count = used;
    return true;
}
int32_t b043_val_datetime_01_app(void* context) {
    UNUSED(context);
    const uint32_t last = UINT32_MAX;
    const uint32_t first = last - 86400U;
    DateTime days[2] = {0};
    size_t count = 0U;
    furi_check(collect_daily_range(first, last, days, 2U, &count));
    furi_check(count == 2U);
    furi_check(days[0].year == 2106U && days[0].month == 2U && days[0].day == 6U && days[0].weekday == 6U);
    furi_check(days[1].year == 2106U && days[1].month == 2U && days[1].day == 7U && days[1].weekday == 7U);
    furi_check(days[0].hour == 6U && days[0].minute == 28U && days[0].second == 15U);
    furi_check(days[1].hour == 6U && days[1].minute == 28U && days[1].second == 15U);

    DateTime untouched[2] = {
        {.hour=1U,.minute=2U,.second=3U,.day=4U,.month=5U,.year=2006U,.weekday=6U},
        {.hour=7U,.minute=8U,.second=9U,.day=10U,.month=11U,.year=2012U,.weekday=2U},
    };
    const DateTime before[2] = {untouched[0], untouched[1]};
    size_t sentinel_count = 77U;
    furi_check(!collect_daily_range(first, last - 1U, untouched, 2U, &sentinel_count));
    furi_check(sentinel_count == 77U);
    for(size_t i = 0; i < 2U; ++i) {
        furi_check(untouched[i].year == before[i].year && untouched[i].month == before[i].month && untouched[i].day == before[i].day);
        furi_check(untouched[i].hour == before[i].hour && untouched[i].minute == before[i].minute && untouched[i].second == before[i].second && untouched[i].weekday == before[i].weekday);
    }
    return 0;
}