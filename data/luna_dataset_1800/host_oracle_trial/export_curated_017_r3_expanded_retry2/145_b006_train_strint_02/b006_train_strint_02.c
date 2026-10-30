#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_strint_02_app(void* context) {
    UNUSED(context);
const char input[]="2048:-17"; char* end=NULL; uint32_t seq=0U; int32_t v=0;
    furi_check(strint_to_uint32(input,&end,&seq,10U)==StrintParseNoError && *end==':' && seq==2048U);
    char* tail=NULL; furi_check(strint_to_int32(end+1,&tail,&v,10U)==StrintParseNoError && *tail=='\0' && v==-17);
    return 0;
}
