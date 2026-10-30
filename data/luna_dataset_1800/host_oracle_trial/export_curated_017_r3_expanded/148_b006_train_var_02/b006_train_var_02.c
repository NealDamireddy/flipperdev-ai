#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b006_train_var_02_app(void* context) {
    UNUSED(context);
uint8_t stream[16]={0U}; size_t n=0U; const uint32_t values[2]={127U,300U};
    for(size_t i=0;i<2U;i++){uint8_t p[5]={0U};size_t z=varint_uint32_pack(values[i],p);n+=varint_uint32_pack((uint32_t)z,stream+n);memcpy(stream+n,p,z);n+=z;}
    size_t cur=0U; for(size_t i=0;i<2U;i++){uint32_t len=0U;size_t h=varint_uint32_unpack(&len,stream+cur,n-cur);cur+=h;furi_check(len>0U && len<=n-cur);uint32_t v=0U;size_t used=varint_uint32_unpack(&v,stream+cur,len);furi_check(used==len && v==values[i]);cur+=len;} furi_check(cur==n);
    return 0;
}
