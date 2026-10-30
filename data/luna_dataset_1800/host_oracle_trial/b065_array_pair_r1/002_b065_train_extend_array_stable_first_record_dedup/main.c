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


static bool stable_unique_first_indices(const SimpleArray* input,size_t* first_indices,size_t capacity,size_t* unique_count) {
    if(!input || !first_indices || !unique_count) { return false; }
    size_t count=(size_t)simple_array_get_count(input);
    if(count>capacity) { return false; }
    size_t used=0U;
    for(size_t i=0U;i<count;i++) {
        const TelemetryRecord* current=(const TelemetryRecord*)simple_array_cget(input,(uint32_t)i);
        bool seen=false;
        for(size_t j=0U;j<used;j++) {
            const TelemetryRecord* prior=(const TelemetryRecord*)simple_array_cget(input,(uint32_t)first_indices[j]);
            if(furi_string_equal(prior->label,current->label)) { seen=true; break; }
        }
        if(!seen) { first_indices[used++]=i; }
    }
    *unique_count=used;
    return true;
}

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

    SimpleArray* readings=simple_array_alloc(&record_config);
    simple_array_init(readings,5U);
    const char* labels[]={"TEMP","VOLT","TEMP","RSSI","VOLT"};
    const int32_t values[]={42,3300,99,-54,5000};
    for(uint32_t i=0U;i<5U;i++) {
        TelemetryRecord* item=(TelemetryRecord*)simple_array_get(readings,i);
        furi_string_set_str(item->label,labels[i]);
        item->value=values[i];
    }
    size_t first_indices[5]={0U,0U,0U,0U,0U};
    size_t unique_count=0U;
    furi_check(stable_unique_first_indices(readings,first_indices,5U,&unique_count));
    furi_check(unique_count==3U && first_indices[0]==0U && first_indices[1]==1U && first_indices[2]==3U);
    const TelemetryRecord* first_temp=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[0]);
    const TelemetryRecord* first_volt=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[1]);
    const TelemetryRecord* first_rssi=(const TelemetryRecord*)simple_array_cget(readings,(uint32_t)first_indices[2]);
    furi_check(furi_string_equal_str(first_temp->label,"TEMP") && first_temp->value==42);
    furi_check(furi_string_equal_str(first_volt->label,"VOLT") && first_volt->value==3300);
    furi_check(furi_string_equal_str(first_rssi->label,"RSSI") && first_rssi->value==-54);
    furi_check(simple_array_get_count(readings)==5U);
    simple_array_free(readings);

    simple_array_free(snapshot); simple_array_free(live);
    return 0;
}
