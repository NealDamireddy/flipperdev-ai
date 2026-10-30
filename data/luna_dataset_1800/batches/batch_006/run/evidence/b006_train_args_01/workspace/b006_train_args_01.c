#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/args.h>
#include <lib/toolbox/path.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_args_01_app(void* context) {
    UNUSED(context);
FuriString* args=furi_string_alloc_set_str("\"/ext/week 1.csv\" 8,-3,15");
    FuriString* path=furi_string_alloc(); FuriString* ext=furi_string_alloc(); FuriString* row=furi_string_alloc(); FuriString* report=furi_string_alloc();
    furi_check(args_read_probably_quoted_string_and_trim(args,path)); path_extract_ext_str(path,ext); furi_check(furi_string_equal_str(ext,".csv"));
    furi_check(args_read_string_and_trim(args,row) && furi_string_empty(args));
    const char* p=furi_string_get_cstr(row); int32_t sum=0; size_t n=0U;
    while(*p){char* end=NULL; int32_t v=0; furi_check(strint_to_int32(p,&end,&v,10U)==StrintParseNoError); furi_check(end>p && (*end==',' || *end=='\0')); sum+=v; n++; p=(*end==',')?end+1:end;}
    furi_string_printf(report,"%zu:%ld",n,(long)sum); furi_check(furi_string_equal_str(report,"3:20"));
    furi_string_free(report); furi_string_free(row); furi_string_free(ext); furi_string_free(path); furi_string_free(args);
    return 0;
}
