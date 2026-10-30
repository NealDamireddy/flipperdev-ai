#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b011_val_datetime_04_main(void* context) {
    UNUSED(context);
    DateTime last = {.hour=23U, .minute=59U, .second=59U, .day=31U, .month=12U, .year=2099U, .weekday=4U};
    uint32_t next_stamp = datetime_datetime_to_timestamp(&last) + 1U;
    DateTime next = {0}; datetime_timestamp_to_datetime(next_stamp, &next);
    furi_check(next.year == 2100U && next.month == 1U && next.day == 1U);
    furi_check(next.hour == 0U && next.minute == 0U && next.second == 0U && next.weekday == 5U);
    furi_check(!datetime_validate_datetime(&next));
    return 0;
}
