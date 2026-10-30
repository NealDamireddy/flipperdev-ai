#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/str_buffer.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_str_01_app(void* context) {
    UNUSED(context);
FuriString* row=furi_string_alloc_set_str("TEMP;42;OK"); FuriString* key=furi_string_alloc(); FuriString* num=furi_string_alloc(); FuriString* status=furi_string_alloc(); FuriString* out=furi_string_alloc();
    furi_string_set_n(key,row,0U,4U); furi_string_set_n(num,row,5U,2U); furi_string_set_n(status,row,8U,2U);
    int32_t value=0; char* end=NULL; furi_check(strint_to_int32(furi_string_get_cstr(num),&end,&value,10U)==StrintParseNoError && *end=='\0' && value==42);
    furi_check(furi_string_equal_str(status,"OK")); furi_string_printf(out,"%s=%ld;%s",furi_string_get_cstr(key),(long)value,furi_string_get_cstr(status));
    furi_check(furi_string_equal_str(out,"TEMP=42;OK")); furi_string_free(out);furi_string_free(status);furi_string_free(num);furi_string_free(key);furi_string_free(row);
    return 0;
}
