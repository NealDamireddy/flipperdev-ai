#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <string.h>
typedef struct { char key[32]; char value[32]; bool last; uint32_t calls; } Capture;
static void capture(const char* key,const char* value,bool last,void* context) {
    Capture* c=context; strcpy(c->key,key); strcpy(c->value,value); c->last=last; c->calls++;
}
int32_t b032_train_property_single_key_string_app(void* p) {
    UNUSED(p); Capture c={0}; FuriString* key=furi_string_alloc(); FuriString* value=furi_string_alloc();
    PropertyValueContext ctx={.key=key,.value=value,.out=capture,.sep=':',.last=true,.context=&c};
    property_value_out(&ctx,NULL,1U,"serial","FZ-1042");
    furi_check(c.calls==1U && strcmp(c.key,"serial")==0 && strcmp(c.value,"FZ-1042")==0 && c.last);
    furi_string_free(value); furi_string_free(key); return 0;
}
