#include <furi.h>
#include <lib/toolbox/strint.h>

int32_t b006_train_strint_01_app(void* context) {
    UNUSED(context);
const char row[]="12,-4,8"; const char* p=row; int32_t sum=0,min=INT32_MAX,max=INT32_MIN; size_t n=0U;
    while(*p){char* end=NULL; int32_t v=0; furi_check(strint_to_int32(p,&end,&v,10U)==StrintParseNoError); furi_check(end>p && (*end==',' || *end=='\0')); if(v<min)min=v; if(v>max)max=v; sum+=v; n++; p=(*end==',')?end+1:end;}
    furi_check(n==3U && min==-4 && max==12 && sum==16 && sum/(int32_t)n==5);
    return 0;
}
