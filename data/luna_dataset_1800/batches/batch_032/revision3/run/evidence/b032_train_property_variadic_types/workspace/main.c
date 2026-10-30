#include <furi.h>
#include <core/string.h>
#include <lib/toolbox/property.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { char key[64]; char value[64]; bool last; uint32_t calls; } Capture;
static void capture(const char* key,const char* value,bool last,void* context) {
    Capture* c=context; furi_check(strlen(key)<sizeof(c->key)); furi_check(strlen(value)<sizeof(c->value));
    strcpy(c->key,key); strcpy(c->value,value); c->last=last; c->calls++;
}
int32_t b032_train_property_variadic_types_app(void* p) {
    UNUSED(p); Capture c={0}; FuriString* key=furi_string_alloc(); FuriString* value=furi_string_alloc();
    PropertyValueContext ctx={.key=key,.value=value,.out=capture,.sep='/',.last=false,.context=&c};
    double celsius = strtod("21.5", NULL);
    property_value_out(&ctx,"%04X:%d:%.1f",3U,"sensor","temperature","reading",42U,-3,celsius);
    furi_check(c.calls==1U && strcmp(c.key,"sensor/temperature/reading")==0);
    furi_check(strcmp(c.value,"002A:-3:21.5")==0 && !c.last);
    furi_string_free(value); furi_string_free(key); return 0;
}
