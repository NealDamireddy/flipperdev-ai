#include <furi.h>
#include <lib/datetime/datetime.h>
#include <stddef.h>
#include <stdint.h>
static bool next_weekday(uint32_t base, uint8_t requested_weekday, uint32_t* output) {
    if(requested_weekday < 1U || requested_weekday > 7U) return false;
    DateTime current = {0};
    datetime_timestamp_to_datetime(base, &current);
    if(current.weekday < 1U || current.weekday > 7U) return false;
    uint32_t days = (requested_weekday + 7U - current.weekday) % 7U;
    if(days == 0U) days = 7U;
    const uint32_t delta = days * 86400U;
    if(delta > UINT32_MAX - base) return false;
    *output = base + delta;
    return true;
}
int32_t b041_val_datetime_01_app(void* context) {
    UNUSED(context);
    DateTime start = {.hour=9U,.minute=30U,.second=0U,.day=29U,.month=1U,.year=2027U,.weekday=5U};
    const uint32_t start_timestamp = datetime_datetime_to_timestamp(&start);
    uint32_t next = 0U;
    furi_check(next_weekday(start_timestamp, 1U, &next));
    DateTime monday = {0};
    datetime_timestamp_to_datetime(next, &monday);
    furi_check(monday.year == 2027U && monday.month == 2U && monday.day == 1U && monday.weekday == 1U);
    furi_check(monday.hour == 9U && monday.minute == 30U && monday.second == 0U);

    const uint32_t near_limit = UINT32_MAX - 1000U;
    DateTime edge = {0};
    datetime_timestamp_to_datetime(near_limit, &edge);
    const uint8_t following_weekday = (edge.weekday == 7U) ? 1U : (uint8_t)(edge.weekday + 1U);
    uint32_t untouched = 0x12345678U;
    furi_check(!next_weekday(near_limit, following_weekday, &untouched));
    furi_check(untouched == 0x12345678U);
    return 0;
}