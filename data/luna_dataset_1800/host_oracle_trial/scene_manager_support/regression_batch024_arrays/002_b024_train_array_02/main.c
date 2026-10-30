#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>

typedef struct { FuriString* label; int32_t value; } TelemetryRecord;
static void record_init(SimpleArrayElement* element) {
    TelemetryRecord* r = (TelemetryRecord*)element; r->label = furi_string_alloc(); r->value = 0;
}
static void record_reset(SimpleArrayElement* element) {
    TelemetryRecord* r = (TelemetryRecord*)element; furi_string_free(r->label); r->label = NULL; r->value = 0;
}
static void record_copy(SimpleArrayElement* element, const SimpleArrayElement* other) {
    TelemetryRecord* dst = (TelemetryRecord*)element; const TelemetryRecord* src = (const TelemetryRecord*)other;
    furi_string_set(dst->label, src->label); dst->value = src->value;
}
static const SimpleArrayConfig record_config = {.init=record_init,.reset=record_reset,.copy=record_copy,.type_size=sizeof(TelemetryRecord)};

int32_t b024_train_array_02_app(void* p) {
    UNUSED(p);
    SimpleArray* live = simple_array_alloc(&record_config); SimpleArray* snapshot = simple_array_alloc(&record_config);
    simple_array_init(live, 2U); simple_array_init(snapshot, 1U);
    TelemetryRecord* a = (TelemetryRecord*)simple_array_get(live, 0U);
    TelemetryRecord* b = (TelemetryRecord*)simple_array_get(live, 1U);
    furi_string_set_str(a->label, "battery_mv"); a->value = 4020;
    furi_string_set_str(b->label, "board_c"); b->value = 31;
    simple_array_copy(snapshot, live);
    furi_string_set_str(a->label, "battery_raw"); a->value = 3990;
    const TelemetryRecord* saved = (const TelemetryRecord*)simple_array_cget(snapshot, 0U);
    furi_check(furi_string_equal_str(saved->label, "battery_mv") && saved->value == 4020);
    furi_check(simple_array_get_count(snapshot) == 2U);
    simple_array_free(snapshot); simple_array_free(live);
    return 0;
}
