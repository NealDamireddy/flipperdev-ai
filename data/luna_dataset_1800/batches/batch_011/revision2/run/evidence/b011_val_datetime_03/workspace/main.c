#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b011_val_datetime_03_main(void* context) {
    UNUSED(context);
    DateTime input = {.hour=23U, .minute=59U, .second=58U, .day=29U, .month=2U, .year=2024U, .weekday=4U};
    uint32_t stamp = datetime_datetime_to_timestamp(&input);
    DateTime output = {0}; datetime_timestamp_to_datetime(stamp, &output);
    furi_check(output.year == 2024U && output.month == 2U && output.day == 29U);
    furi_check(output.hour == 23U && output.minute == 59U && output.second == 58U && output.weekday == 4U);
    return 0;
}
