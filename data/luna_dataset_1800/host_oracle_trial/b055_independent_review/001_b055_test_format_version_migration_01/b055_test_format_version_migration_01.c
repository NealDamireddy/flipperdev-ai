#include <furi.h>
#include <lib/flipper_format/flipper_format.h>
#include <string.h>

typedef struct {
    uint32_t interval;
    uint32_t burst;
    uint32_t enabled;
} CapturePlan;

static bool parse_plan(FlipperFormat* format, CapturePlan* output) {
    if(!format || !output || !flipper_format_rewind(format)) return false;
    FuriString* file_type = furi_string_alloc();
    uint32_t version = 0U;
    CapturePlan staged = {.interval = 100U, .burst = 1U, .enabled = 1U};
    bool valid = flipper_format_read_header(format, file_type, &version);
    valid = valid && strcmp(furi_string_get_cstr(file_type), "CapturePlan") == 0;
    if(valid && version == 1U) {
        valid = flipper_format_read_uint32(format, "Interval", &staged.interval, 1U);
    } else if(valid && version == 2U) {
        valid = flipper_format_read_uint32(format, "Interval", &staged.interval, 1U);
        valid = valid && flipper_format_read_uint32(format, "Burst", &staged.burst, 1U);
        valid = valid && flipper_format_read_uint32(format, "Enabled", &staged.enabled, 1U);
    } else {
        valid = false;
    }
    valid = valid && staged.interval >= 10U && staged.interval <= 1000U;
    valid = valid && staged.burst >= 1U && staged.burst <= 8U;
    valid = valid && staged.enabled <= 1U;
    if(valid) *output = staged;
    furi_string_free(file_type);
    return valid;
}

static FlipperFormat* make_v1(void) {
    FlipperFormat* format = flipper_format_string_alloc();
    const uint32_t interval = 40U;
    furi_check(flipper_format_write_header_cstr(format, "CapturePlan", 1U));
    furi_check(flipper_format_write_uint32(format, "Interval", &interval, 1U));
    return format;
}

static FlipperFormat* make_v2(uint32_t interval, uint32_t burst, uint32_t enabled) {
    FlipperFormat* format = flipper_format_string_alloc();
    furi_check(flipper_format_write_header_cstr(format, "CapturePlan", 2U));
    furi_check(flipper_format_write_uint32(format, "Interval", &interval, 1U));
    furi_check(flipper_format_write_uint32(format, "Burst", &burst, 1U));
    furi_check(flipper_format_write_uint32(format, "Enabled", &enabled, 1U));
    return format;
}

int32_t b055_test_format_version_migration_01_app(void* context) {
    UNUSED(context);
    CapturePlan plan = {0U, 0U, 0U};
    FlipperFormat* v1 = make_v1();
    furi_check(parse_plan(v1, &plan));
    furi_check(plan.interval == 40U && plan.burst == 1U && plan.enabled == 1U);
    flipper_format_free(v1);
    FlipperFormat* v2 = make_v2(125U, 3U, 0U);
    furi_check(parse_plan(v2, &plan));
    furi_check(plan.interval == 125U && plan.burst == 3U && plan.enabled == 0U);
    flipper_format_free(v2);
    CapturePlan sentinel = {777U, 6U, 1U};
    FlipperFormat* invalid = make_v2(125U, 0U, 1U);
    furi_check(!parse_plan(invalid, &sentinel));
    furi_check(sentinel.interval == 777U && sentinel.burst == 6U && sentinel.enabled == 1U);
    flipper_format_free(invalid);
    return 0;
}
