#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b006_train_var_01_app(void* context) {
    UNUSED(context);
uint8_t data[16]={0U}; size_t n=varint_uint32_pack(2U,data); n+=varint_int32_pack(-9,data+n); n+=varint_int32_pack(40,data+n);
    uint32_t count=0U; size_t cur=varint_uint32_unpack(&count,data,n); furi_check(count==2U); int32_t got[2]={0};
    for(uint32_t i=0;i<count;i++){size_t used=varint_int32_unpack(&got[i],data+cur,n-cur);furi_check(used>0U);cur+=used;}
    furi_check(got[0]==-9 && got[1]==40 && cur==n);
    return 0;
}
