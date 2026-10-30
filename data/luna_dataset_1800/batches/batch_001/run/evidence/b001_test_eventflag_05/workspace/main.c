#include <furi.h>

int32_t b001_test_eventflag_05_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f=furi_event_flag_alloc(); furi_check(f); const uint32_t a=1U<<0U,b=1U<<2U,c=1U<<6U; furi_check(furi_event_flag_set(f,a|b|c)==(a|b|c)); uint32_t got=furi_event_flag_wait(f,a|b,0U,0U); furi_check((got&(a|b))==(a|b)); furi_check(furi_event_flag_get(f)==c); furi_event_flag_free(f);
    return 0;
}
