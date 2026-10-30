#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_strint_03_app(void* context) {
    UNUSED(context);
const char text[]="0x10,020,16"; const char* p=text; uint32_t ids[3]={0U}; size_t n=0U; bool unique=true;
    while(*p){char* end=NULL; uint32_t x=0U; furi_check(strint_to_uint32(p,&end,&x,0U)==StrintParseNoError && end>p); for(size_t i=0;i<n;i++) if(ids[i]==x) unique=false; furi_check(n<3U); ids[n++]=x; p=(*end==',')?end+1:end;}
    furi_check(n==3U && !unique);
    return 0;
}
