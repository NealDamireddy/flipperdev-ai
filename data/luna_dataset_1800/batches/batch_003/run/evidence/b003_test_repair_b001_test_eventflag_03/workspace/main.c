#include <furi.h>

int32_t b001_test_eventflag_03_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f=furi_event_flag_alloc(); furi_check(f); const uint32_t mask=(1U<<0U)|(1U<<6U),hit=1U<<6U; uint32_t got=furi_event_flag_wait(f,mask,FuriFlagNoClear,0U); furi_check(got==(uint32_t)FuriFlagErrorResource); furi_check(furi_event_flag_get(f)==0U); furi_check(furi_event_flag_set(f,hit)==hit); got=furi_event_flag_wait(f,mask,FuriFlagNoClear,0U); furi_check(got==hit); furi_check(furi_event_flag_get(f)==hit); furi_event_flag_free(f);
    return 0;
}
