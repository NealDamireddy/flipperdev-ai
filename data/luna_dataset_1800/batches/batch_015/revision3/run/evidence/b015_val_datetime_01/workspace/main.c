#include <furi.h>
#include <lib/datetime/datetime.h>

int32_t b015_val_datetime_01_main(void* context) {
    UNUSED(context);
    DateTime supplied = {.hour=12U, .minute=0U, .second=0U, .day=30U, .month=2U, .year=2025U, .weekday=1U};
    furi_check(datetime_validate_datetime(&supplied));
    uint32_t timestamp = datetime_datetime_to_timestamp(&supplied);
    DateTime normalized = {0};
    datetime_timestamp_to_datetime(timestamp, &normalized);
    furi_check(normalized.year == 2025U && normalized.month == 3U && normalized.day == 2U);
    furi_check(normalized.hour == 12U && normalized.minute == 0U && normalized.second == 0U);
    return 0;
}
