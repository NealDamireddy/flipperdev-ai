#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>
typedef struct { FuriString* key; int32_t value; } Entry;
static void entry_init(SimpleArrayElement* e) {
    Entry* x=(Entry*)e;
    x->key=furi_string_alloc();
    x->value=0;
}
static void entry_reset(SimpleArrayElement* e) {
    Entry* x=(Entry*)e;
    furi_string_free(x->key);
    x->key=NULL;
    x->value=0;
}
static void entry_copy(SimpleArrayElement* e,const SimpleArrayElement* other) {
    Entry* d=(Entry*)e;
    const Entry* s=(const Entry*)other;
    furi_string_set(d->key,s->key);
    d->value=s->value;
}
static const SimpleArrayConfig entry_config={.init=entry_init,.reset=entry_reset,.copy=entry_copy,.type_size=sizeof(Entry)};
typedef struct { char key[16]; int32_t value; } StagedEntry;
static bool parse_signed_field(const char* text,size_t length,int32_t* value) {
    if(length==0U || length>=16U || !value) { return false; }
    size_t i=0U;
    bool negative=false;
    if(text[i]=='-') {
        negative=true;
        i++;
    }
    if(i==length) { return false; }
    int64_t magnitude=0;
    for(;i<length;i++) {
        if(text[i]<'0' || text[i]>'9') { return false; }
        magnitude=magnitude*10+(int64_t)(text[i]-'0');
        if(magnitude>2147483648LL) { return false; }
    }
    int64_t result=negative?-magnitude:magnitude;
    if(result<INT32_MIN || result>INT32_MAX) { return false; }
    *value=(int32_t)result;
    return true;
}
static bool merge_csv_sources(const char* base,const char* overlay,SimpleArray* table,size_t* used) {
    if(!base || !overlay || !table || !used || *used>4U) { return false; }
    StagedEntry staged[4]={
        {.key={0},.value=0},
        {.key={0},.value=0},
        {.key={0},.value=0},
        {.key={0},.value=0},
    };
    for(size_t i=0U;i<*used;i++) {
        const Entry* entry=(const Entry*)simple_array_cget(table,(uint32_t)i);
        const char* key=furi_string_get_cstr(entry->key);
        size_t len=strlen(key);
        if(len==0U || len>=sizeof(staged[i].key)) { return false; }
        memcpy(staged[i].key,key,len+1U);
        staged[i].value=entry->value;
    }
    const char* inputs[]={base,overlay};
    size_t count=*used;
    for(size_t source=0U;source<2U;source++) {
        size_t total=strlen(inputs[source]);
        size_t pos=0U;
        while(pos<total) {
            size_t end=pos;
            while(end<total && inputs[source][end]!='\n') { end++; }
            if(end==pos) { return false; }
            const char* comma=memchr(inputs[source]+pos,',',end-pos);
            if(!comma || comma==inputs[source]+pos || memchr(comma+1,',',(size_t)((inputs[source]+end)-(comma+1)))!=NULL) { return false; }
            size_t key_len=(size_t)(comma-(inputs[source]+pos));
            if(key_len>=sizeof(staged[0].key)) { return false; }
            for(size_t i=0U;i<key_len;i++) {
                char ch=inputs[source][pos+i];
                if(!((ch>='A'&&ch<='Z')||(ch>='a'&&ch<='z')||(ch>='0'&&ch<='9')||ch=='_')) { return false; }
            }
            int32_t value=0;
            if(!parse_signed_field(comma+1U,(size_t)((inputs[source]+end)-(comma+1)),&value)) { return false; }
            char key[16];
            memcpy(key,inputs[source]+pos,key_len);
            key[key_len]='\0';
            size_t index=0U;
            while(index<count && strcmp(staged[index].key,key)!=0) { index++; }
            if(index==count) {
                if(count>=4U) { return false; }
                memcpy(staged[index].key,key,key_len+1U);
                count++;
            }
            staged[index].value=value;
            pos=(end<total)?end+1U:end;
        }
    }
    for(size_t i=0U;i<count;i++) {
        Entry* entry=(Entry*)simple_array_get(table,(uint32_t)i);
        furi_string_set_str(entry->key,staged[i].key);
        entry->value=staged[i].value;
    }
    for(size_t i=count;i<4U;i++) {
        Entry* entry=(Entry*)simple_array_get(table,(uint32_t)i);
        furi_string_reset(entry->key);
        entry->value=0;
    }
    *used=count;
    return true;
}
static bool entry_is(const SimpleArray* table,size_t i,const char* key,int32_t value) {
    const Entry* entry=(const Entry*)simple_array_cget(table,(uint32_t)i);
    return furi_string_equal_str(entry->key,key) && entry->value==value;
}
int32_t b075_csv_keyed_merge_app(void* p) {
    UNUSED(p);
    SimpleArray* table=simple_array_alloc(&entry_config);
    simple_array_init(table,4U);
    size_t used=0U;
    furi_check(merge_csv_sources("TEMP,42\nVOLT,3300","VOLT,3400\nRSSI,-54\nTEMP,45",table,&used));
    furi_check(used==3U && entry_is(table,0U,"TEMP",45) && entry_is(table,1U,"VOLT",3400) && entry_is(table,2U,"RSSI",-54));
    SimpleArray* snapshot=simple_array_alloc(&entry_config);
    simple_array_init(snapshot,4U);
    simple_array_copy(snapshot,table);
    const char* bad_overlays[]={"TEMP,1\nBADROW","TEMP,2147483648","A,1\nB,2\nC,3\nD,4\nE,5"};
    for(size_t i=0U;i<sizeof(bad_overlays)/sizeof(bad_overlays[0]);i++) {
        furi_check(!merge_csv_sources("TEMP,99",bad_overlays[i],table,&used));
        furi_check(used==3U && entry_is(table,0U,"TEMP",45) && entry_is(table,1U,"VOLT",3400) && entry_is(table,2U,"RSSI",-54));
    }
    furi_check(entry_is(snapshot,0U,"TEMP",45) && entry_is(snapshot,1U,"VOLT",3400) && entry_is(snapshot,2U,"RSSI",-54));
    simple_array_free(snapshot);
    simple_array_free(table);
    return 0;
}
