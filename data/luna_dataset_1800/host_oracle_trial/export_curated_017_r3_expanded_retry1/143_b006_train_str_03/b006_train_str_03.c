#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/str_buffer.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_str_03_app(void* context) {
    UNUSED(context);
FuriString* report=furi_string_alloc(); FuriString* code=furi_string_alloc_set_str("17"); FuriString* message=furi_string_alloc_set_str("timeout");
    int32_t n=0; char* end=NULL; furi_check(strint_to_int32(furi_string_get_cstr(code),&end,&n,10U)==StrintParseNoError && *end=='\0');
    furi_string_printf(report,"ERR %ld\n%s",(long)n,furi_string_get_cstr(message));
    furi_check(furi_string_equal_str(report,"ERR 17\ntimeout") && furi_string_size(report)==14U);
    furi_string_free(message);furi_string_free(code);furi_string_free(report);
    return 0;
}
