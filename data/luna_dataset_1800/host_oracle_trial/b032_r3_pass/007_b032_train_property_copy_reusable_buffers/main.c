#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <string.h>
typedef struct { char keys[2][64]; char values[2][64]; bool last[2]; uint32_t calls; } Capture;
static void capture(const char* key,const char* value,bool last,void* context) {
    Capture* c=context; furi_check(c->calls<2U); uint32_t i=c->calls++;
    furi_check(strlen(key)<sizeof(c->keys[i]) && strlen(value)<sizeof(c->values[i]));
    strcpy(c->keys[i],key); strcpy(c->values[i],value); c->last[i]=last;
}
int32_t b032_train_property_copy_reusable_buffers_app(void* p) {
    UNUSED(p); Capture c={0}; FuriString* key=furi_string_alloc(); FuriString* value=furi_string_alloc();
    PropertyValueContext ctx={.key=key,.value=value,.out=capture,.sep='/',.last=false,.context=&c};
    property_value_out(&ctx,"%s:%04u",3U,"network","interface","name","ethernet-long",7U);
    ctx.last=true; property_value_out(&ctx,"%s:%u",2U,"n","i","up",1U);
    furi_check(c.calls==2U && strcmp(c.keys[0],"network/interface/name")==0);
    furi_check(strcmp(c.values[0],"ethernet-long:0007")==0 && !c.last[0]);
    furi_check(strcmp(c.keys[1],"n/i")==0 && strcmp(c.values[1],"up:1")==0 && c.last[1]);
    furi_string_free(value); furi_string_free(key); return 0;
}
