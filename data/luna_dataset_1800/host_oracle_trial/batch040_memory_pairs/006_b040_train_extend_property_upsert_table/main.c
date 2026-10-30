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

typedef struct { char keys[3][64]; char values[3][64]; bool last[3]; size_t count; size_t completed_batches; } PropertyTable;
static void property_table_upsert(const char* key,const char* value,bool last,void* context){
    PropertyTable* t=context;size_t index=0U;
    while(index<t->count&&strcmp(t->keys[index],key)!=0)index++;
    if(index==t->count){furi_check(t->count<COUNT_OF(t->keys));furi_check(strlen(key)<sizeof(t->keys[index]));strcpy(t->keys[index],key);t->count++;}
    furi_check(strlen(value)<sizeof(t->values[index]));strcpy(t->values[index],value);t->last[index]=last;if(last)t->completed_batches++;
}

int32_t b032_train_property_copy_reusable_buffers_app(void* p) {
    UNUSED(p); Capture c={0}; FuriString* key=furi_string_alloc(); FuriString* value=furi_string_alloc();
    PropertyValueContext ctx={.key=key,.value=value,.out=capture,.sep='/',.last=false,.context=&c};
    property_value_out(&ctx,"%s:%04u",3U,"network","interface","name","ethernet-long",7U);
    ctx.last=true; property_value_out(&ctx,"%s:%u",2U,"n","i","up",1U);
    furi_check(c.calls==2U && strcmp(c.keys[0],"network/interface/name")==0);
    furi_check(strcmp(c.values[0],"ethernet-long:0007")==0 && !c.last[0]);
    furi_check(strcmp(c.keys[1],"n/i")==0 && strcmp(c.values[1],"up:1")==0 && c.last[1]);
    PropertyTable table={0};FuriString* table_key=furi_string_alloc();FuriString* table_value=furi_string_alloc();
    PropertyValueContext table_ctx={.key=table_key,.value=table_value,.out=property_table_upsert,.sep='/',.last=false,.context=&table};
    property_value_out(&table_ctx,NULL,2U,"node","status","booting");
    property_value_out(&table_ctx,NULL,2U,"node","rssi","-54");
    table_ctx.last=true;property_value_out(&table_ctx,NULL,2U,"node","status","ready");
    furi_check(table.count==2U&&table.completed_batches==1U);
    furi_check(strcmp(table.keys[0],"node/status")==0&&strcmp(table.values[0],"ready")==0&&table.last[0]);
    furi_check(strcmp(table.keys[1],"node/rssi")==0&&strcmp(table.values[1],"-54")==0&&!table.last[1]);
    furi_string_free(table_value);furi_string_free(table_key);
    furi_string_free(value); furi_string_free(key); return 0;
}
