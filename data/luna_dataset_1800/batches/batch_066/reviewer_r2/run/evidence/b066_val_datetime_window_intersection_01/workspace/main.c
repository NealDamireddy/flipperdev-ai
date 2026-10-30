#include <furi.h>
#include <datetime/datetime.h>
#include <stdint.h>

typedef struct {
    uint32_t start;
    uint32_t end;
    bool start_inclusive;
    bool end_inclusive;
} TimeWindow;

typedef struct {
    uint32_t start;
    uint32_t end;
    bool start_inclusive;
    bool end_inclusive;
} Intersection;

static bool intersect(TimeWindow left, TimeWindow right, Intersection* result) {
    Intersection staged = {0U, 0U, false, false};
    if(left.start > right.start) {
        staged.start = left.start;
        staged.start_inclusive = left.start_inclusive;
    } else if(left.start < right.start) {
        staged.start = right.start;
        staged.start_inclusive = right.start_inclusive;
    } else {
        staged.start = left.start;
        staged.start_inclusive = left.start_inclusive && right.start_inclusive;
    }
    if(left.end < right.end) {
        staged.end = left.end;
        staged.end_inclusive = left.end_inclusive;
    } else if(left.end > right.end) {
        staged.end = right.end;
        staged.end_inclusive = right.end_inclusive;
    } else {
        staged.end = left.end;
        staged.end_inclusive = left.end_inclusive && right.end_inclusive;
    }
    if(staged.start > staged.end ||
       (staged.start == staged.end && !(staged.start_inclusive && staged.end_inclusive))) {
        return false;
    }
    *result = staged;
    return true;
}

int32_t b066_val_datetime_window_intersection_01_app(void* context) {
    (void)context;
    DateTime early = {.hour = 8U, .minute = 0U, .second = 0U, .day = 10U, .month = 6U, .year = 2028U, .weekday = 1U};
    DateTime noon = {.hour = 12U, .minute = 0U, .second = 0U, .day = 10U, .month = 6U, .year = 2028U, .weekday = 1U};
    DateTime late = {.hour = 14U, .minute = 0U, .second = 0U, .day = 10U, .month = 6U, .year = 2028U, .weekday = 1U};
    uint32_t t_early = datetime_datetime_to_timestamp(&early);
    uint32_t t_noon = datetime_datetime_to_timestamp(&noon);
    uint32_t t_late = datetime_datetime_to_timestamp(&late);
    Intersection found = {77U, 88U, true, true};
    TimeWindow left = {t_early, t_noon, true, false};
    TimeWindow right = {t_noon, t_late, true, true};
    furi_check(!intersect(left, right, &found));
    furi_check(found.start == 77U && found.end == 88U);
    left.end_inclusive = true;
    furi_check(intersect(left, right, &found));
    furi_check(found.start == t_noon && found.end == t_noon);
    furi_check(found.start_inclusive && found.end_inclusive);
    left = (TimeWindow){UINT32_MAX - 3600U, UINT32_MAX, true, true};
    right = (TimeWindow){UINT32_MAX, UINT32_MAX, true, true};
    furi_check(intersect(left, right, &found));
    furi_check(found.start == UINT32_MAX && found.end == UINT32_MAX);
    return 0;
}
