#include <furi.h>
#include <lib/toolbox/varint.h>

int32_t b006_train_var_03_app(void* context) {
    UNUSED(context);
const uint8_t wire[]={0xACU,0x02U,0x80U}; size_t cur=0U; uint32_t v=0U;
    size_t used=varint_uint32_unpack(&v,wire+cur,sizeof(wire)-cur); furi_check(v==300U && used==2U); cur+=used; size_t start=cur;
    bool complete=false; for(size_t i=cur;i<sizeof(wire);i++) if((wire[i]&0x80U)==0U) complete=true;
    if(complete)cur+=varint_uint32_unpack(&v,wire+cur,sizeof(wire)-cur);
    furi_check(!complete && cur==start && cur==2U);
    return 0;
}
