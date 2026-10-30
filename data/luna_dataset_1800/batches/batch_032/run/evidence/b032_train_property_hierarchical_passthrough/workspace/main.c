#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <string.h>
typedef struct { char key[64]; char value[64]; bool last; uint32_t calls; } Capture;
static void capture(const char* key,const char* value,bool last,void* context) {
    Capture* c=context; furi_check(strlen(key)<sizeof(c->key)); furi_check(strlen(value)<sizeof(c->value));
    strcpy(c->key,key); strcpy(c->value,value); c->last=last; c->calls++;
}
int32_t b032_train_property_hierarchical_passthrough_app(void* p) {
    UNUSED(p); Capture c={0}; FuriString* key=furi_string_alloc(); FuriString* value=furi_string_alloc();
    PropertyValueContext ctx={.key=key,.value=value,.out=capture,.sep='/',.last=false,.context=&c};
    property_value_out(&ctx,NULL,3U,"device","radio","channel","11");
    furi_check(c.calls==1U && strcmp(c.key,"device/radio/channel")==0 && strcmp(c.value,"11")==0 && !c.last);
    ctx.last=true; property_value_out(&ctx,"%u%%",2U,"device","battery",86U);
    furi_check(c.calls==2U && strcmp(c.key,"device/battery")==0 && strcmp(c.value,"86%")==0 && c.last);
    furi_string_free(value); furi_string_free(key); return 0;
}
