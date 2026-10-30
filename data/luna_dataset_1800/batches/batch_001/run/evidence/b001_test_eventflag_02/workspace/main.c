#include <furi.h>

int32_t b001_test_eventflag_02_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f=furi_event_flag_alloc(); furi_check(f); const uint32_t a=1U<<3U,b=1U<<5U; furi_check(furi_event_flag_set(f,a)==a); uint32_t got=furi_event_flag_wait(f,a|b,FuriFlagWaitAll|FuriFlagNoClear,0U); furi_check(got==(uint32_t)FuriFlagErrorResource); furi_check(furi_event_flag_get(f)==a); furi_check(furi_event_flag_set(f,b)==(a|b)); got=furi_event_flag_wait(f,a|b,FuriFlagWaitAll|FuriFlagNoClear,0U); furi_check(got==(a|b)); furi_check(furi_event_flag_get(f)==(a|b)); furi_event_flag_free(f);
    return 0;
}
