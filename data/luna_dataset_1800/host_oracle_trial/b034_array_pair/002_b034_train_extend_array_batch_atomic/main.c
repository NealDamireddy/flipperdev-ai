#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>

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


#include <string.h>
typedef struct { const char* key; int32_t value; } RecordUpdate;
typedef enum { BatchOk, BatchDuplicateKey, BatchUnknownKey } BatchError;
static TelemetryRecord* find_record(SimpleArray* array,const char* key) {
    for(uint32_t i=0U;i<simple_array_get_count(array);i++) {
        TelemetryRecord* r=(TelemetryRecord*)simple_array_get(array,i);
        if(furi_string_equal_str(r->label,key)) return r;
    }
    return NULL;
}
static bool apply_batch_atomic(SimpleArray* live,const RecordUpdate* updates,uint32_t count,BatchError* error) {
    if(!live || !updates || !error || count==0U) return false;
    for(uint32_t i=0U;i<count;i++) for(uint32_t j=0U;j<i;j++) {
        if(strcmp(updates[i].key,updates[j].key)==0) { *error=BatchDuplicateKey; return false; }
    }
    for(uint32_t i=0U;i<count;i++) {
        if(!find_record(live,updates[i].key)) { *error=BatchUnknownKey; return false; }
    }
    for(uint32_t i=0U;i<count;i++) find_record(live,updates[i].key)->value=updates[i].value;
    *error=BatchOk; return true;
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

    BatchError batch_error=BatchOk;
    const RecordUpdate duplicate[]={{"battery_raw",1111},{"battery_raw",2222}};
    furi_check(!apply_batch_atomic(live,duplicate,2U,&batch_error) && batch_error==BatchDuplicateKey);
    furi_check(find_record(live,"battery_raw")->value==3990 && find_record(live,"board_c")->value==31);
    const RecordUpdate missing[]={{"battery_raw",1111},{"missing_key",2222}};
    furi_check(!apply_batch_atomic(live,missing,2U,&batch_error) && batch_error==BatchUnknownKey);
    furi_check(find_record(live,"battery_raw")->value==3990 && find_record(live,"board_c")->value==31);
    const RecordUpdate valid[]={{"battery_raw",4100},{"board_c",32}};
    furi_check(apply_batch_atomic(live,valid,2U,&batch_error) && batch_error==BatchOk);
    furi_check(find_record(live,"battery_raw")->value==4100 && find_record(live,"board_c")->value==32);
    saved=(const TelemetryRecord*)simple_array_cget(snapshot,0U);
    furi_check(furi_string_equal_str(saved->label,"battery_mv") && saved->value==4020);
    furi_check(((const TelemetryRecord*)simple_array_cget(snapshot,1U))->value==31);
    simple_array_free(snapshot); simple_array_free(live);
    return 0;
}
