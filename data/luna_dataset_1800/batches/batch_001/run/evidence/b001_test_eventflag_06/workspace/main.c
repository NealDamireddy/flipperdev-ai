#include <furi.h>

int32_t b001_test_eventflag_06_main(void* context) {
    UNUSED(context);
    FuriEventFlag* f=furi_event_flag_alloc(); furi_check(f); const uint32_t a=1U<<1U,b=1U<<6U; furi_check(furi_event_flag_set(f,a)==a); furi_check(furi_event_flag_set(f,b)==(a|b)); furi_check(furi_event_flag_get(f)==(a|b)); uint32_t before=furi_event_flag_clear(f,a); furi_check(before==(a|b)); furi_check(furi_event_flag_get(f)==b); furi_event_flag_free(f);
    return 0;
}
