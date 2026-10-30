#include <furi.h>

int32_t b001_test_eventflag_04_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f=furi_event_flag_alloc(); furi_check(f); const uint32_t a=1U<<2U,b=1U<<5U,c=1U<<7U; furi_check(furi_event_flag_set(f,a|b|c)==(a|b|c)); uint32_t before=furi_event_flag_clear(f,a|b); furi_check(before==(a|b|c)); furi_check(furi_event_flag_get(f)==c); before=furi_event_flag_clear(f,c); furi_check(before==c); furi_check(furi_event_flag_get(f)==0U); furi_event_flag_free(f);
    return 0;
}
